"""
Agent Status API.

GET /agents           - list cached status of all four downstream agents
GET /agents/{name}     - status of a single agent
POST /agents/refresh   - force an immediate re-poll of all agents
"""

from fastapi import APIRouter, HTTPException

from app.models import AgentName, AgentStatusRecord
from app.orchestrator import refresh_all_agent_statuses
from app.state import manager_state

router = APIRouter(prefix="/agents", tags=["Agent Status"])


@router.get("", response_model=list[AgentStatusRecord], summary="List status of all agents")
async def list_agents():
    return await manager_state.get_agent_statuses()


@router.get(
    "/{agent_name}", response_model=AgentStatusRecord, summary="Get status of a single agent"
)
async def get_agent(agent_name: str):
    try:
        agent = AgentName(agent_name)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown agent '{agent_name}'. Valid agents: {[a.value for a in AgentName]}",
        )
    return await manager_state.get_agent_status(agent)


@router.post("/refresh", summary="Force refresh of all agent statuses")
async def refresh_agents():
    await refresh_all_agent_statuses()
    return await manager_state.get_agent_statuses()
