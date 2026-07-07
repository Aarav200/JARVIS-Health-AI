"""
Forecasting & scoring engine for the Analytics Agent.

Implements, using pandas + numpy only (no heavy ML dependencies so the
service is lightweight and fast to deploy):

  - Medicine demand forecasting  (per medicine, per district)
  - Patient inflow forecasting   (per district)
  - Hospital performance scoring (composite weighted index)

Forecasting method
-------------------
For each time series we combine:
  1. A linear trend component fit with numpy.polyfit (degree 1) over the
     historical daily series.
  2. A day-of-week seasonality component (average deviation from trend
     for each weekday), which captures weekly demand cycles common in
     healthcare data (e.g. lower footfall on Sundays).

forecast(t) = trend(t) + seasonal_component[weekday(t)]

This is a well-established, explainable baseline technique (trend +
seasonal decomposition) suitable for operational planning without
requiring a training pipeline or external ML services.
"""
from datetime import timedelta
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from app.config import get_settings
from app.utils.logger import logger

settings = get_settings()
DATA_DIR = Path(settings.DATA_DIR)


class ForecastService:
    def __init__(self) -> None:
        self.patients_path = DATA_DIR / "patients.csv"
        self.medicines_path = DATA_DIR / "medicines.csv"
        self.hospitals_path = DATA_DIR / "hospitals.csv"
        self.districts_path = DATA_DIR / "districts.csv"

    # ------------------------------------------------------------------ #
    # Data loading helpers
    # ------------------------------------------------------------------ #
    def load_patients(self) -> pd.DataFrame:
        df = pd.read_csv(self.patients_path, parse_dates=["visit_date"])
        return df

    def load_medicines(self) -> pd.DataFrame:
        df = pd.read_csv(self.medicines_path, parse_dates=["date"])
        return df

    def load_hospitals(self) -> pd.DataFrame:
        return pd.read_csv(self.hospitals_path)

    def load_districts(self) -> pd.DataFrame:
        return pd.read_csv(self.districts_path)

    # ------------------------------------------------------------------ #
    # Generic trend + seasonality forecaster
    # ------------------------------------------------------------------ #
    @staticmethod
    def _trend_seasonal_forecast(series: pd.Series, days_ahead: int) -> pd.DataFrame:
        """
        series: pandas Series indexed by daily pd.Timestamp with numeric values.
        Returns DataFrame with columns [date, forecast].
        """
        series = series.sort_index()
        series = series.asfreq("D").interpolate(limit_direction="both").fillna(0)

        x = np.arange(len(series))
        y = series.values.astype(float)

        if len(series) >= 2:
            slope, intercept = np.polyfit(x, y, 1)
        else:
            slope, intercept = 0.0, float(y[0]) if len(y) else 0.0

        trend = slope * x + intercept
        residuals = y - trend

        weekday_seasonal = {}
        for wd in range(7):
            mask = series.index.weekday == wd
            weekday_seasonal[wd] = float(np.mean(residuals[mask])) if mask.any() else 0.0

        last_date = series.index[-1]
        future_dates = [last_date + timedelta(days=i) for i in range(1, days_ahead + 1)]
        future_x = np.arange(len(series), len(series) + days_ahead)
        future_trend = slope * future_x + intercept

        forecasts = []
        for i, d in enumerate(future_dates):
            seasonal = weekday_seasonal.get(d.weekday(), 0.0)
            value = max(0.0, future_trend[i] + seasonal)
            forecasts.append({"date": d.strftime("%Y-%m-%d"), "forecast": round(value, 2)})

        return pd.DataFrame(forecasts), float(slope)

    # ------------------------------------------------------------------ #
    # 1. Medicine demand forecast
    # ------------------------------------------------------------------ #
    def forecast_medicine_demand(
        self, district: Optional[str] = None, medicine_name: Optional[str] = None, days_ahead: int = 7
    ) -> dict:
        df = self.load_medicines()
        if district:
            df = df[df["district"].str.lower() == district.lower()]
        if medicine_name:
            df = df[df["medicine_name"].str.lower() == medicine_name.lower()]

        if df.empty:
            return {"message": "No historical medicine data found for the given filters.", "medicines": {}}

        results = {}
        for med, group in df.groupby("medicine_name"):
            daily = group.groupby("date")["units_dispensed"].sum()
            forecast_df, slope = self._trend_seasonal_forecast(daily, days_ahead)
            trend_label = "increasing" if slope > 0.05 else ("decreasing" if slope < -0.05 else "stable")
            results[med] = {
                "historical_daily_avg": round(float(daily.mean()), 2),
                "trend": trend_label,
                "forecast": forecast_df.to_dict(orient="records"),
                "recommended_stock_next_period": int(round(forecast_df["forecast"].sum() * 1.15)),  # 15% safety buffer
            }

        # Rank medicines by projected demand to flag top priorities
        ranked = sorted(results.items(), key=lambda kv: sum(f["forecast"] for f in kv[1]["forecast"]), reverse=True)
        top_medicines = [name for name, _ in ranked[:5]]

        return {
            "district": district or "all",
            "days_ahead": days_ahead,
            "top_priority_medicines": top_medicines,
            "medicines": results,
        }

    # ------------------------------------------------------------------ #
    # 2. Patient inflow forecast
    # ------------------------------------------------------------------ #
    def forecast_patient_inflow(self, district: Optional[str] = None, days_ahead: int = 7) -> dict:
        df = self.load_patients()
        if district:
            df = df[df["district"].str.lower() == district.lower()]

        if df.empty:
            return {"message": "No historical patient data found for the given filters.", "forecast": []}

        daily = df.groupby(df["visit_date"].dt.floor("D")).size()
        daily.index.name = "date"
        forecast_df, slope = self._trend_seasonal_forecast(daily, days_ahead)
        trend_label = "increasing" if slope > 0.05 else ("decreasing" if slope < -0.05 else "stable")

        by_condition = (
            df.groupby("condition").size().sort_values(ascending=False).head(5).to_dict()
        )

        return {
            "district": district or "all",
            "days_ahead": days_ahead,
            "historical_daily_avg": round(float(daily.mean()), 2),
            "trend": trend_label,
            "forecast": forecast_df.to_dict(orient="records"),
            "top_conditions": by_condition,
            "recommended_staffing_buffer_pct": 15 if trend_label == "increasing" else 5,
        }

    # ------------------------------------------------------------------ #
    # 3. Hospital performance score
    # ------------------------------------------------------------------ #
    @staticmethod
    def _score_component(value: float, ideal: float, higher_is_better: bool, tolerance: float) -> float:
        """Normalize a raw metric to a 0-100 sub-score around an ideal target."""
        diff = abs(value - ideal)
        score = max(0.0, 100.0 - (diff / tolerance) * 100.0)
        if not higher_is_better and value > ideal:
            score = max(0.0, 100.0 - ((value - ideal) / tolerance) * 100.0)
        return round(min(score, 100.0), 2)

    def hospital_performance_score(self, district: Optional[str] = None) -> dict:
        df = self.load_hospitals()
        if district:
            df = df[df["district"].str.lower() == district.lower()]

        if df.empty:
            return {"message": "No hospital data found for the given filters.", "hospitals": []}

        weights = {
            "bed_occupancy_rate": 0.20,   # ideal ~ 85%
            "avg_wait_time_minutes": 0.15,  # lower is better, ideal ~ 20 min
            "patient_satisfaction_pct": 0.25,  # higher is better, ideal 100
            "staff_to_patient_ratio": 0.15,   # ideal ~ 0.3 (1 staff per ~3 patients)
            "equipment_uptime_pct": 0.15,     # higher is better, ideal 100
            "readmission_rate_pct": 0.10,     # lower is better, ideal ~ 5%
        }

        rows = []
        for _, r in df.iterrows():
            s_occupancy = self._score_component(r["bed_occupancy_rate"], 85, True, 40)
            s_wait = self._score_component(r["avg_wait_time_minutes"], 20, False, 60)
            s_satisfaction = self._score_component(r["patient_satisfaction_pct"], 100, True, 40)
            s_staff_ratio = self._score_component(r["staff_to_patient_ratio"], 0.30, True, 0.30)
            s_uptime = self._score_component(r["equipment_uptime_pct"], 100, True, 40)
            s_readmission = self._score_component(r["readmission_rate_pct"], 5, False, 25)

            composite = (
                s_occupancy * weights["bed_occupancy_rate"]
                + s_wait * weights["avg_wait_time_minutes"]
                + s_satisfaction * weights["patient_satisfaction_pct"]
                + s_staff_ratio * weights["staff_to_patient_ratio"]
                + s_uptime * weights["equipment_uptime_pct"]
                + s_readmission * weights["readmission_rate_pct"]
            )

            grade = (
                "A" if composite >= 85 else
                "B" if composite >= 70 else
                "C" if composite >= 55 else
                "D"
            )

            rows.append({
                "hospital_name": r["hospital_name"],
                "district": r["district"],
                "composite_score": round(composite, 2),
                "grade": grade,
                "sub_scores": {
                    "bed_occupancy": s_occupancy,
                    "wait_time": s_wait,
                    "patient_satisfaction": s_satisfaction,
                    "staffing_ratio": s_staff_ratio,
                    "equipment_uptime": s_uptime,
                    "readmission_rate": s_readmission,
                },
            })

        rows.sort(key=lambda r: r["composite_score"], reverse=True)
        avg_score = round(float(np.mean([r["composite_score"] for r in rows])), 2)

        return {
            "district": district or "all",
            "average_score": avg_score,
            "hospitals": rows,
        }


forecast_service = ForecastService()
