"""
Dashboard API.

GET /dashboard/summary - single aggregated JSON payload the frontend
dashboard polls: agent statuses, task counts, and recent logs, all in
one call so the UI doesn't need to make four separate requests.
"""

from fastapi import APIRouter

from app.models import AgentHealthState, DashboardSummary
from app.orchestrator import refresh_all_agent_statuses
from app.state import manager_state

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummary, summary="Aggregated dashboard data")
async def dashboard_summary():
    await refresh_all_agent_statuses()

    agent_statuses = await manager_state.get_agent_statuses()
    task_counts = await manager_state.task_counts()
    recent_logs = await manager_state.get_logs(limit=25)
    recent_tasks = await manager_state.get_recent_tasks(limit=25)

    agents_online = sum(1 for a in agent_statuses if a.state == AgentHealthState.ONLINE)
    agents_offline = sum(1 for a in agent_statuses if a.state != AgentHealthState.ONLINE)

    return DashboardSummary(
        manager_status="online",
        total_agents=len(agent_statuses),
        agents_online=agents_online,
        agents_offline=agents_offline,
        tasks_queued=task_counts["queued"],
        tasks_running=task_counts["running"],
        tasks_completed=task_counts["completed"],
        tasks_failed=task_counts["failed"],
        recent_logs=recent_logs,
        agent_statuses=agent_statuses,
        recent_tasks=recent_tasks,
    )
