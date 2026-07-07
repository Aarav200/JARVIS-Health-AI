"""
JARVIS Health AI - Manager Agent
FastAPI application entrypoint.

The Manager Agent orchestrates four independently running agents
(Vision, Operations, Communication, Analytics). It contains no
business logic of its own - only routing, task tracking, health
monitoring, and logging for the orchestration layer itself.
"""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app import __version__
from app.config import get_settings
from app.models import LogLevel
from app.orchestrator import heartbeat_loop, refresh_all_agent_statuses
from app.routers import agents, dashboard, health, logs, orchestration, tasks, workflow
from app.state import manager_state
from app.routers import camera
from app.routers import voice

settings = get_settings()

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await manager_state.add_log(
        LogLevel.INFO, "Manager Agent starting up", source="manager"
    )
    try:
        await refresh_all_agent_statuses()
    except Exception as exc:  # defensive: startup must never crash on agent unavailability
        await manager_state.add_log(
            LogLevel.WARNING,
            f"Initial agent health check encountered an issue: {exc}",
            source="manager",
        )

    # Continuous heartbeat: keep polling every agent's /health on a fixed
    # interval for the lifetime of the process (not just once at startup).
    manager_state.heartbeat_task = asyncio.create_task(heartbeat_loop())

    yield

    # Shutdown
    if manager_state.heartbeat_task:
        manager_state.heartbeat_task.cancel()
        try:
            await manager_state.heartbeat_task
        except asyncio.CancelledError:
            pass
    await manager_state.add_log(
        LogLevel.INFO, "Manager Agent shutting down", source="manager"
    )


app = FastAPI(
    title=settings.app_name,
    description=(
        "Pure orchestration layer for JARVIS Health AI. Routes requests to the "
        "Vision, Operations, Communication, and Analytics agents, tracks tasks, "
        "monitors agent health, and exposes a live dashboard. Contains no "
        "domain business logic."
    ),
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- API routers ---
app.include_router(health.router)
app.include_router(camera.router)
app.include_router(voice.router)
app.include_router(agents.router)
app.include_router(tasks.router)
app.include_router(logs.router)
app.include_router(dashboard.router)
app.include_router(orchestration.router)
app.include_router(workflow.router)

# --- Static dashboard UI ---
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def serve_dashboard():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api", tags=["Root"], summary="API root info")
async def api_root():
    return {
        "service": settings.app_name,
        "version": __version__,
        "environment": settings.environment,
        "role": "orchestration-only manager agent",
        "endpoints": {
            "dashboard_ui": "/",
            "dashboard_summary": "/dashboard/summary",
            "health": "/health",
            "agents": "/agents",
            "tasks": "/tasks",
            "logs": "/logs",
            "vision": "POST /vision (multipart camera frame)",
            "operations": "POST /operations {action, payload}",
            "communication": "POST /communication {action, payload}",
            "analytics": "POST /analytics {action, payload}",
            "auto_orchestrate": "POST /orchestrate",
            "patient_cycle_workflow": "POST /workflow/patient-cycle (Vision -> Operations -> Communication)",
            "workflow_history": "GET /workflow",
            "docs": "/docs",
        },
    }
