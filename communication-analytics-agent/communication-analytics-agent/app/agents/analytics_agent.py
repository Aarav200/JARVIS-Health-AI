"""
Analytics Agent
================
Responsible for:
  - District reports (daily / weekly), with Gemini-generated narrative
  - Demand forecast, Medicine forecast, Patient forecast
  - Hospital Performance Score
  - Building the District Dashboard JSON consumed by the web dashboard
  - Persisting daily/weekly reports to disk under REPORTS_DIR
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import pandas as pd

from app.config import get_settings
from app.services.forecast_service import forecast_service
from app.services.gemini_service import gemini_service
from app.utils.logger import logger

settings = get_settings()
REPORTS_DIR = Path(settings.REPORTS_DIR)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


class AnalyticsAgent:
    def __init__(self) -> None:
        self.forecast = forecast_service
        self.gemini = gemini_service

    # ------------------------------------------------------------------ #
    # Forecasts (delegates to forecast_service, exposed at the agent level)
    # ------------------------------------------------------------------ #
    def demand_forecast(self, district: Optional[str], days_ahead: int) -> dict:
        return self.forecast.forecast_medicine_demand(district=district, days_ahead=days_ahead)

    def medicine_forecast(self, district: Optional[str], medicine_name: Optional[str], days_ahead: int) -> dict:
        return self.forecast.forecast_medicine_demand(
            district=district, medicine_name=medicine_name, days_ahead=days_ahead
        )

    def patient_forecast(self, district: Optional[str], days_ahead: int) -> dict:
        return self.forecast.forecast_patient_inflow(district=district, days_ahead=days_ahead)

    def hospital_performance_score(self, district: Optional[str]) -> dict:
        return self.forecast.hospital_performance_score(district=district)

    def run_full_forecast(self, district: Optional[str], days_ahead: int) -> dict:
        return {
            "demand_forecast": self.demand_forecast(district, days_ahead),
            "patient_forecast": self.patient_forecast(district, days_ahead),
            "hospital_performance": self.hospital_performance_score(district),
        }

    # ------------------------------------------------------------------ #
    # Core stats computation used by reports & dashboard
    # ------------------------------------------------------------------ #
    def _compute_district_stats(self, district: Optional[str], since_days: int) -> dict:
        patients = self.forecast.load_patients()
        medicines = self.forecast.load_medicines()
        hospitals = self.forecast.load_hospitals()

        cutoff = patients["visit_date"].max() - pd.Timedelta(days=since_days)

        if district:
            patients = patients[patients["district"].str.lower() == district.lower()]
            medicines = medicines[medicines["district"].str.lower() == district.lower()]
            hospitals = hospitals[hospitals["district"].str.lower() == district.lower()]

        recent_patients = patients[patients["visit_date"] > cutoff]
        recent_medicines = medicines[pd.to_datetime(medicines["date"]) > cutoff]

        total_patients = int(len(recent_patients))
        total_medicine_units = int(recent_medicines["units_dispensed"].sum())
        top_condition = (
            recent_patients["condition"].value_counts().idxmax() if not recent_patients.empty else "N/A"
        )
        top_medicine = (
            recent_medicines.groupby("medicine_name")["units_dispensed"].sum().idxmax()
            if not recent_medicines.empty else "N/A"
        )

        # Simple trend: compare first half vs second half of the window
        if not recent_patients.empty:
            mid = cutoff + (patients["visit_date"].max() - cutoff) / 2
            first_half = len(recent_patients[recent_patients["visit_date"] <= mid])
            second_half = len(recent_patients[recent_patients["visit_date"] > mid])
            if second_half > first_half * 1.1:
                trend = "rising patient volume"
            elif second_half < first_half * 0.9:
                trend = "declining patient volume"
            else:
                trend = "stable patient volume"
        else:
            trend = "insufficient data"

        hospital_scores = self.forecast.hospital_performance_score(district=district)
        avg_hospital_score = hospital_scores.get("average_score", 0)

        return {
            "district": district or "all districts",
            "window_days": since_days,
            "total_patients": total_patients,
            "total_medicine_units": total_medicine_units,
            "top_condition": top_condition,
            "top_medicine": top_medicine,
            "trend": trend,
            "avg_hospital_score": avg_hospital_score,
            "hospitals_evaluated": len(hospital_scores.get("hospitals", [])),
        }

    # ------------------------------------------------------------------ #
    # District Report (daily / weekly)
    # ------------------------------------------------------------------ #
    def generate_report(self, report_type: str, district: Optional[str], include_narrative: bool = True) -> dict:
        since_days = 1 if report_type == "daily" else 7
        stats = self._compute_district_stats(district, since_days)

        narrative = ""
        if include_narrative:
            scope_label = f"{district or 'all districts'} ({report_type} report)"
            narrative = self.gemini.generate_report_narrative(stats, scope_label)

        forecasts = {
            "medicine_demand": self.demand_forecast(district, settings.FORECAST_DEFAULT_DAYS),
            "patient_inflow": self.patient_forecast(district, settings.FORECAST_DEFAULT_DAYS),
        }

        report = {
            "report_type": report_type,
            "district": district or "all",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "statistics": stats,
            "narrative_summary": narrative,
            "forecasts": forecasts,
        }

        file_path = self._persist_report(report, report_type, district)
        report["file_path"] = str(file_path)
        return report

    def _persist_report(self, report: dict, report_type: str, district: Optional[str]) -> Path:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        district_slug = (district or "all").lower().replace(" ", "_")
        filename = f"{report_type}_report_{district_slug}_{timestamp}.json"
        file_path = REPORTS_DIR / filename
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, default=str)
        logger.info(f"Report persisted -> {file_path}")
        return file_path

    # ------------------------------------------------------------------ #
    # District Dashboard JSON (used by the web dashboard's charts)
    # ------------------------------------------------------------------ #
    def build_district_dashboard(self) -> dict:
        districts_df = self.forecast.load_districts()
        district_names = districts_df["district"].tolist()

        dashboard = {"generated_at": datetime.now(timezone.utc).isoformat(), "districts": []}

        for district in district_names:
            stats = self._compute_district_stats(district, since_days=7)
            hospital_scores = self.forecast.hospital_performance_score(district=district)
            demand = self.forecast.forecast_medicine_demand(district=district, days_ahead=7)
            patient_fc = self.forecast.forecast_patient_inflow(district=district, days_ahead=7)

            dashboard["districts"].append({
                "district": district,
                "statistics": stats,
                "hospital_performance": hospital_scores,
                "medicine_demand_forecast": demand.get("top_priority_medicines", []),
                "patient_forecast_next_7_days": patient_fc.get("forecast", []),
            })

        file_path = REPORTS_DIR / "district_dashboard.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(dashboard, f, indent=2, default=str)
        logger.info(f"District dashboard JSON persisted -> {file_path}")

        dashboard["file_path"] = str(file_path)
        return dashboard


analytics_agent = AnalyticsAgent()
