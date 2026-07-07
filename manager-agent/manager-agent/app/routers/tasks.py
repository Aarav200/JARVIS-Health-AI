"""
Task Queue API.

GET /tasks             - recent task history (most recent first)
GET /tasks/{task_id}   - a single task's full record
GET /tasks/queue/depth - current number of tasks waiting in queue
"""

from fastapi import APIRouter, HTTPException, Query

from app.models import TaskRecord
from app.state import manager_state

router = APIRouter(prefix="/tasks", tags=["Task Queue"])


@router.get("", response_model=list[TaskRecord], summary="List recent tasks")
async def list_tasks(limit: int = Query(default=50, ge=1, le=500)):
    return await manager_state.get_recent_tasks(limit=limit)


@router.get("/queue/depth", summary="Current queue depth and status counts")
async def queue_depth():
    depth = await manager_state.queue_depth()
    counts = await manager_state.task_counts()
    return {"queue_depth": depth, **counts}


@router.get("/{task_id}", response_model=TaskRecord, summary="Get a single task by ID")
async def get_task(task_id: str):
    task = await manager_state.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")
    return task
