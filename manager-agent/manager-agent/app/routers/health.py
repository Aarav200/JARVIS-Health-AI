"""
Health Status API.

GET /health - Manager's own health plus the cached health of every
downstream agent. Also triggers a fresh concurrent poll of all agents
before responding, so the data is never stale by more than one round trip.
"""

from fastapi import APIRouter

from app import __version__
from app.models import HealthResponse
from app.orchestrator import refresh_all_agent_statuses
from app.state import manager_state

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Manager + agents health status")
async def health():
    await refresh_all_agent_statuses()
    agent_statuses = await manager_state.get_agent_statuses()
    return HealthResponse(
        manager_status="online",
        version=__version__,
        agents=agent_statuses,
    )


@router.get("/health/live", summary="Liveness probe (manager only, no downstream calls)")
async def liveness():
    return {"status": "alive"}


@router.get("/health/ready", summary="Readiness probe (manager only, no downstream calls)")
async def readiness():
    return {"status": "ready"}
