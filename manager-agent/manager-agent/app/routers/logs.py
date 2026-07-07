"""
Logs API.

GET /logs - recent orchestration logs (most recent first), optionally
filtered by level.
"""

from typing import Optional

from fastapi import APIRouter, Query

from app.models import LogEntry, LogLevel
from app.state import manager_state

router = APIRouter(prefix="/logs", tags=["Logs"])


@router.get("", response_model=list[LogEntry], summary="List recent logs")
async def list_logs(
    limit: int = Query(default=100, ge=1, le=1000),
    level: Optional[LogLevel] = Query(default=None),
):
    return await manager_state.get_logs(limit=limit, level=level)
