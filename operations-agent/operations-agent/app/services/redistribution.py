"""
Analytics service built on top of Pandas.

Responsible for two of the PHC Operations Agent's core responsibilities:
  1. Low Stock Alerts   -> flag inventory items at/under their reorder level.
  2. Redistribution     -> recommend transferring surplus medicine from a
                            well-stocked PHC to a PHC that is running low,
                            preferring PHCs within the same district.

Example (per the spec):
    PHC A - Paracetamol - 10 left   (reorder level, say, 30 -> LOW STOCK)
    Nearby PHC - Paracetamol - 100 available (well above its own reorder level)
    -> Recommend transfer from "Nearby PHC" to "PHC A".
"""
from __future__ import annotations

import sqlite3

import pandas as pd

from app.config import get_settings

settings = get_settings()


def _load_inventory_dataframe(conn: sqlite3.Connection) -> pd.DataFrame:
    query = """
        SELECT mi.id, mi.phc_id, p.name AS phc_name, p.district,
               mi.medicine_name, mi.quantity, mi.unit, mi.reorder_level
        FROM medicine_inventory mi
        JOIN phc p ON p.id = mi.phc_id
    """
    df = pd.read_sql_query(query, conn)
    return df


def compute_low_stock_alerts(conn: sqlite3.Connection) -> list[dict]:
    """Return every inventory row at or below its reorder level, ranked by
    severity (most critical first)."""
    df = _load_inventory_dataframe(conn)
    if df.empty:
        return []

    low = df[df["quantity"] <= df["reorder_level"]].copy()
    if low.empty:
        return []

    low["shortfall"] = low["reorder_level"] - low["quantity"]

    def _severity(row) -> str:
        if row["quantity"] <= 0:
            return "critical"
        if row["reorder_level"] > 0 and row["quantity"] <= 0.5 * row["reorder_level"]:
            return "critical"
        return "warning"

    low["severity"] = low.apply(_severity, axis=1)
    low = low.sort_values(
        by=["severity", "shortfall"], ascending=[True, False]
    )  # 'critical' sorts before 'warning' alphabetically

    records = low.to_dict(orient="records")
    return [
        {
            "phc_id": int(r["phc_id"]),
            "phc_name": r["phc_name"],
            "district": r["district"],
            "medicine_name": r["medicine_name"],
            "quantity": int(r["quantity"]),
            "reorder_level": int(r["reorder_level"]),
            "unit": r["unit"],
            "shortfall": int(r["shortfall"]),
            "severity": r["severity"],
        }
        for r in records
    ]


def compute_redistribution_recommendations(conn: sqlite3.Connection) -> list[dict]:
    """
    For every medicine that is short at one or more PHCs, look for PHCs
    carrying a safe surplus of that same medicine and recommend a transfer.

    Matching preference:
      1. PHCs in the same district as the deficit PHC.
      2. Any other PHC with surplus, sorted by largest surplus first.

    A PHC only "donates" stock if, after the buffer, it still keeps at least
    its own reorder level plus a safety buffer (REDISTRIBUTION_SAFETY_BUFFER).
    """
    df = _load_inventory_dataframe(conn)
    if df.empty:
        return []

    buffer = settings.REDISTRIBUTION_SAFETY_BUFFER
    recommendations: list[dict] = []

    for medicine_name, group in df.groupby("medicine_name"):
        group = group.copy()
        group["deficit"] = (group["reorder_level"] - group["quantity"]).clip(lower=0)
        group["surplus"] = (
            group["quantity"] - group["reorder_level"] - buffer
        ).clip(lower=0)

        deficit_rows = group[group["deficit"] > 0].sort_values(
            "deficit", ascending=False
        )
        # Mutable copy of surplus availability we can decrement as we allocate.
        surplus_pool = group[group["surplus"] > 0][
            ["phc_id", "phc_name", "district", "surplus", "unit"]
        ].copy()

        if deficit_rows.empty or surplus_pool.empty:
            continue

        surplus_pool = surplus_pool.set_index("phc_id")

        for _, deficit_row in deficit_rows.iterrows():
            remaining_need = int(deficit_row["deficit"])
            to_district = deficit_row["district"]
            to_phc_id = int(deficit_row["phc_id"])

            if remaining_need <= 0:
                continue

            # Rank candidate donors: same-district first, then by surplus desc.
            candidates = surplus_pool[surplus_pool["surplus"] > 0].copy()
            candidates = candidates[candidates.index != to_phc_id]
            if candidates.empty:
                continue

            candidates["same_district"] = candidates["district"] == to_district
            candidates = candidates.sort_values(
                by=["same_district", "surplus"], ascending=[False, False]
            )

            for from_phc_id, donor in candidates.iterrows():
                if remaining_need <= 0:
                    break
                available_surplus = int(surplus_pool.loc[from_phc_id, "surplus"])
                if available_surplus <= 0:
                    continue

                transfer_qty = min(available_surplus, remaining_need)
                if transfer_qty <= 0:
                    continue

                same_district = donor["district"] == to_district
                recommendations.append(
                    {
                        "medicine_name": medicine_name,
                        "unit": donor["unit"],
                        "from_phc_id": int(from_phc_id),
                        "from_phc_name": donor["phc_name"],
                        "from_district": donor["district"],
                        "from_available_surplus": available_surplus,
                        "to_phc_id": to_phc_id,
                        "to_phc_name": deficit_row["phc_name"],
                        "to_district": to_district,
                        "to_current_quantity": int(deficit_row["quantity"]),
                        "to_reorder_level": int(deficit_row["reorder_level"]),
                        "recommended_transfer_qty": transfer_qty,
                        "same_district": bool(same_district),
                        "note": (
                            f"Transfer {transfer_qty} {donor['unit']} of {medicine_name} "
                            f"from {donor['phc_name']} ({donor['district']}) to "
                            f"{deficit_row['phc_name']} ({to_district}) — "
                            f"{'same district' if same_district else 'nearest available surplus'}."
                        ),
                    }
                )

                surplus_pool.loc[from_phc_id, "surplus"] = (
                    available_surplus - transfer_qty
                )
                remaining_need -= transfer_qty

    # Most impactful recommendations first.
    recommendations.sort(key=lambda r: r["recommended_transfer_qty"], reverse=True)
    return recommendations
