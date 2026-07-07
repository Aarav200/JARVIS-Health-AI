"""
PHC Operations Agent — FastAPI application entrypoint.

Run with:
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
"""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db, is_database_empty
from app.routers import alerts, beds, dashboard, doctors, footfall, generic_update, inventory, phc, tests
from app.routers import admin_beds, admin_doctors, admin_inventory, patients, queue
from app.seed import seed_database

settings = get_settings()

logging.basicConfig(level=settings.LOG_LEVEL.upper())
logger = logging.getLogger("phc_operations_agent")

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "REST API for managing Primary Health Centre (PHC) operations: "
        "medicine inventory, bed management, doctor attendance, diagnostic "
        "test availability, patient footfall, low-stock alerting, and "
        "cross-PHC medicine redistribution recommendations."
    ),
    version="1.0.0",
    contact={"name": "PHC Operations Agent"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    logger.info("Initializing database schema at %s", settings.DATABASE_PATH)
    init_db()
    if settings.SEED_ON_STARTUP and is_database_empty():
        logger.info("Database is empty and SEED_ON_STARTUP=true — seeding sample data.")
        seed_database()
    else:
        logger.info("Skipping seed step (database already populated or seeding disabled).")


@app.get("/", tags=["Health"])
def root():
    """Basic service info."""
    return {
        "service": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Health"])
def health_check():
    """Liveness/readiness probe."""
    return {"status": "ok"}


# --- Feature routers -------------------------------------------------------
app.include_router(phc.router)
app.include_router(inventory.router)
app.include_router(beds.router)
app.include_router(doctors.router)
app.include_router(tests.router)
app.include_router(footfall.router)
app.include_router(alerts.router)
app.include_router(dashboard.router)
app.include_router(generic_update.router)

# --- Admin Dashboard CRUD routers (additive; new, unprefixed paths) --------
app.include_router(admin_doctors.router)
app.include_router(admin_inventory.router)
app.include_router(admin_beds.router)
app.include_router(patients.router)
app.include_router(queue.router)
