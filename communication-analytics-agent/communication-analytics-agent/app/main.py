"""
Communication & Analytics Agent - FastAPI application entrypoint.
"""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agents.analytics_agent import analytics_agent
from app.agents.communication_agent import communication_agent
from app.config import get_settings
from app.models.schemas import (
    EmergencyRequest,
    EmergencyResponse,
    ForecastRequest,
    ForecastResponse,
    ReminderRequest,
    ReminderResponse,
    ReportRequest,
    ReportResponse,
)
from app.utils.logger import logger

settings = get_settings()
scheduler: Optional[BackgroundScheduler] = None

BASE_DIR = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = BASE_DIR / "dashboard"


# ------------------------------------------------------------------ #
# Lifespan: start/stop the background scheduler for automated reports
# ------------------------------------------------------------------ #
@asynccontextmanager
async def lifespan(app: FastAPI):
    global scheduler
    if settings.ENABLE_SCHEDULER:
        scheduler = BackgroundScheduler()
        scheduler.add_job(
            lambda: analytics_agent.generate_report("daily", district=None),
            CronTrigger(hour=settings.DAILY_REPORT_HOUR, minute=0),
            id="daily_report_job",
            replace_existing=True,
        )
        scheduler.add_job(
            lambda: analytics_agent.generate_report("weekly", district=None),
            CronTrigger(day_of_week=settings.WEEKLY_REPORT_WEEKDAY, hour=settings.WEEKLY_REPORT_HOUR, minute=0),
            id="weekly_report_job",
            replace_existing=True,
        )
        scheduler.add_job(
            lambda: analytics_agent.build_district_dashboard(),
            CronTrigger(hour="*/6"),  # refresh dashboard JSON every 6 hours
            id="dashboard_refresh_job",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Background scheduler started (daily/weekly reports + dashboard refresh).")
    # Warm up dashboard JSON at startup so the UI has data immediately
    try:
        analytics_agent.build_district_dashboard()
    except Exception as exc:
        logger.error(f"Initial dashboard build failed: {exc}")

    yield

    if scheduler:
        scheduler.shutdown(wait=False)
        logger.info("Background scheduler stopped.")


app = FastAPI(
    title=settings.APP_NAME,
    description="Communication Agent (SMS/WhatsApp/Voice/Emergency) + "
                 "Analytics Agent (Forecasting, District Reports, Hospital Scoring)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------ #
# Simple API-key auth dependency for state-changing endpoints
# ------------------------------------------------------------------ #
def verify_api_key(x_api_key: str = Header(default="")) -> None:
    if settings.API_KEY and x_api_key != settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header.",
        )


# ------------------------------------------------------------------ #
# Health & root
# ------------------------------------------------------------------ #
@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "twilio_configured": settings.twilio_configured,
        "gemini_configured": settings.gemini_configured,
    }


@app.get("/", tags=["Dashboard"])
def root_dashboard():
    index_path = DASHBOARD_DIR / "index.html"
    return FileResponse(index_path)


# Serve dashboard static assets (css/js) under /static
app.mount("/static", StaticFiles(directory=str(DASHBOARD_DIR)), name="static")


# ------------------------------------------------------------------ #
# Communication Agent endpoints
# ------------------------------------------------------------------ #
@app.post(
    "/api/v1/remind",
    response_model=ReminderResponse,
    tags=["Communication Agent"],
    dependencies=[Depends(verify_api_key)],
    summary="Send a medicine reminder via SMS, WhatsApp, Voice, or auto-fallback",
)
def remind(req: ReminderRequest):
    try:
        return communication_agent.send_medicine_reminder(req)
    except Exception as exc:
        logger.exception("Reminder failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post(
    "/api/v1/remind/voice",
    response_model=ReminderResponse,
    tags=["Communication Agent"],
    dependencies=[Depends(verify_api_key)],
    summary="Send a voice-call medicine reminder explicitly",
)
def remind_voice(req: ReminderRequest):
    try:
        return communication_agent.send_voice_reminder(req)
    except Exception as exc:
        logger.exception("Voice reminder failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post(
    "/api/v1/emergency",
    response_model=EmergencyResponse,
    tags=["Communication Agent"],
    dependencies=[Depends(verify_api_key)],
    summary="Trigger an emergency call/SMS/WhatsApp fan-out with escalation",
)
def emergency(req: EmergencyRequest):
    try:
        return communication_agent.trigger_emergency(req)
    except Exception as exc:
        logger.exception("Emergency trigger failed")
        raise HTTPException(status_code=500, detail=str(exc))


# ------------------------------------------------------------------ #
# Analytics Agent endpoints
# ------------------------------------------------------------------ #
@app.post(
    "/api/v1/forecast",
    response_model=ForecastResponse,
    tags=["Analytics Agent"],
    dependencies=[Depends(verify_api_key)],
    summary="Run demand / medicine / patient / hospital-score forecast",
)
def forecast(req: ForecastRequest):
    try:
        if req.forecast_type == "demand":
            data = analytics_agent.demand_forecast(req.district, req.days_ahead)
        elif req.forecast_type == "medicine":
            data = analytics_agent.medicine_forecast(req.district, req.medicine_name, req.days_ahead)
        elif req.forecast_type == "patient":
            data = analytics_agent.patient_forecast(req.district, req.days_ahead)
        elif req.forecast_type == "hospital_score":
            data = analytics_agent.hospital_performance_score(req.district)
        else:  # all
            data = analytics_agent.run_full_forecast(req.district, req.days_ahead)

        return ForecastResponse(
            forecast_type=req.forecast_type,
            district=req.district,
            days_ahead=req.days_ahead,
            data=data,
        )
    except Exception as exc:
        logger.exception("Forecast failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post(
    "/api/v1/report",
    response_model=ReportResponse,
    tags=["Analytics Agent"],
    dependencies=[Depends(verify_api_key)],
    summary="Generate a daily/weekly district report or the district dashboard JSON",
)
def report(req: ReportRequest):
    try:
        if req.report_type == "district_dashboard":
            data = analytics_agent.build_district_dashboard()
            return ReportResponse(
                report_type=req.report_type,
                district=req.district,
                file_path=data.get("file_path", ""),
                data=data,
            )
        else:
            data = analytics_agent.generate_report(
                report_type=req.report_type.value, district=req.district, include_narrative=req.include_narrative
            )
            return ReportResponse(
                report_type=req.report_type,
                district=req.district,
                file_path=data.get("file_path", ""),
                data=data,
            )
    except Exception as exc:
        logger.exception("Report generation failed")
        raise HTTPException(status_code=500, detail=str(exc))


# ------------------------------------------------------------------ #
# Read-only convenience endpoints for the dashboard frontend
# ------------------------------------------------------------------ #
@app.get("/api/v1/dashboard", tags=["Analytics Agent"], summary="Fetch the latest district dashboard JSON")
def get_dashboard():
    try:
        return analytics_agent.build_district_dashboard()
    except Exception as exc:
        logger.exception("Dashboard fetch failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/v1/districts", tags=["Analytics Agent"], summary="List available districts")
def list_districts():
    df = analytics_agent.forecast.load_districts()
    return df.to_dict(orient="records")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.APP_HOST, port=settings.APP_PORT, reload=True)
