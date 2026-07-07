"""
In-memory orchestration state for the Manager Agent.

Holds:
  - Task queue + task history
  - Rolling log buffer
  - Cached agent health/status records

This is intentionally NOT a database. The Manager Agent is a thin
orchestration layer; state here is operational/observability data about
orchestration itself, not domain data (which lives inside each agent).
"""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime
from typing import Optional

from app.config import get_settings
from app.models import (
    AgentHealthState,
    AgentName,
    AgentStatusRecord,
    CameraFrameMeta,
    CameraFrameRecord,
    LogEntry,
    LogLevel,
    TaskRecord,
    TaskStatus,
)

settings = get_settings()


class ManagerState:
    """Thread-safe (asyncio-safe) container for manager runtime state."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

        # Task queue (pending work) + full history (bounded deque)
        self.task_queue: asyncio.Queue[TaskRecord] = asyncio.Queue()
        self.task_history: deque[TaskRecord] = deque(maxlen=settings.max_task_history)
        self._tasks_by_id: dict[str, TaskRecord] = {}

        # Rolling logs
        self.logs: deque[LogEntry] = deque(maxlen=settings.max_log_entries)

        # Agent status cache, seeded with all four known agents
        self.agent_statuses: dict[AgentName, AgentStatusRecord] = {
            AgentName.VISION: AgentStatusRecord(
                agent=AgentName.VISION, base_url=settings.vision_agent_url
            ),
            AgentName.OPERATIONS: AgentStatusRecord(
                agent=AgentName.OPERATIONS, base_url=settings.operations_agent_url
            ),
            AgentName.COMMUNICATION: AgentStatusRecord(
                agent=AgentName.COMMUNICATION, base_url=settings.communication_agent_url
            ),
            AgentName.ANALYTICS: AgentStatusRecord(
                agent=AgentName.ANALYTICS, base_url=settings.analytics_agent_url
            ),
        }

        # Camera module streaming: latest analyzed frame (image + detections)
        # pushed from the browser-based Camera module, plus a bounded
        # metadata-only history (no image bytes) for the dashboard feed.
        self.latest_camera_frame: Optional[CameraFrameRecord] = None
        self.camera_frame_history: deque[CameraFrameMeta] = deque(
            maxlen=settings.camera_frame_history_size
        )

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    async def add_log(
        self,
        level: LogLevel,
        message: str,
        source: str = "manager",
        context: Optional[dict] = None,
    ) -> LogEntry:
        entry = LogEntry(level=level, message=message, source=source, context=context or {})
        async with self._lock:
            self.logs.append(entry)
        return entry

    async def get_logs(
        self, limit: int = 100, level: Optional[LogLevel] = None
    ) -> list[LogEntry]:
        async with self._lock:
            items = list(self.logs)
        if level:
            items = [i for i in items if i.level == level]
        return list(reversed(items))[:limit]

    # ------------------------------------------------------------------
    # Task queue
    # ------------------------------------------------------------------
    async def enqueue_task(self, task: TaskRecord) -> TaskRecord:
        async with self._lock:
            self._tasks_by_id[task.task_id] = task
        await self.task_queue.put(task)
        return task

    async def mark_running(self, task: TaskRecord) -> None:
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.utcnow()
        async with self._lock:
            self._tasks_by_id[task.task_id] = task

    async def mark_completed(self, task: TaskRecord, result: dict) -> None:
        task.status = TaskStatus.COMPLETED
        task.result = result
        task.completed_at = datetime.utcnow()
        async with self._lock:
            self._tasks_by_id[task.task_id] = task
            self.task_history.append(task)

    async def mark_failed(self, task: TaskRecord, error: str) -> None:
        task.status = TaskStatus.FAILED
        task.error = error
        task.completed_at = datetime.utcnow()
        async with self._lock:
            self._tasks_by_id[task.task_id] = task
            self.task_history.append(task)

    async def get_task(self, task_id: str) -> Optional[TaskRecord]:
        async with self._lock:
            return self._tasks_by_id.get(task_id)

    async def get_recent_tasks(self, limit: int = 50) -> list[TaskRecord]:
        async with self._lock:
            history = list(self.task_history)
        return list(reversed(history))[:limit]

    async def queue_depth(self) -> int:
        return self.task_queue.qsize()

    async def task_counts(self) -> dict[str, int]:
        async with self._lock:
            all_tasks = list(self._tasks_by_id.values())
        return {
            "queued": sum(1 for t in all_tasks if t.status == TaskStatus.QUEUED),
            "running": sum(1 for t in all_tasks if t.status == TaskStatus.RUNNING),
            "completed": sum(1 for t in all_tasks if t.status == TaskStatus.COMPLETED),
            "failed": sum(1 for t in all_tasks if t.status == TaskStatus.FAILED),
        }

    # ------------------------------------------------------------------
    # Agent status
    # ------------------------------------------------------------------
    async def update_agent_status(
        self,
        agent: AgentName,
        state: AgentHealthState,
        latency_ms: Optional[float] = None,
        detail: Optional[str] = None,
    ) -> AgentStatusRecord:
        async with self._lock:
            record = self.agent_statuses[agent]
            record.state = state
            record.last_checked = datetime.utcnow()
            record.last_latency_ms = latency_ms
            record.detail = detail
            if state == AgentHealthState.ONLINE:
                record.consecutive_failures = 0
            else:
                record.consecutive_failures += 1
            self.agent_statuses[agent] = record
        return record

    async def get_agent_statuses(self) -> list[AgentStatusRecord]:
        async with self._lock:
            return list(self.agent_statuses.values())

    async def get_agent_status(self, agent: AgentName) -> AgentStatusRecord:
        async with self._lock:
            return self.agent_statuses[agent]

    # ------------------------------------------------------------------
    # Camera module streaming
    # ------------------------------------------------------------------
    async def set_latest_camera_frame(self, record: CameraFrameRecord) -> None:
        async with self._lock:
            self.latest_camera_frame = record
            self.camera_frame_history.append(
                CameraFrameMeta(
                    patient_detected=record.patient_detected,
                    fall_detected=record.fall_detected,
                    medicine_taken=record.medicine_taken,
                    doctor_present=record.doctor_present,
                    queue_count=record.queue_count,
                    emergency=record.emergency,
                    received_at=record.received_at,
                )
            )

    async def get_latest_camera_frame(self) -> Optional[CameraFrameRecord]:
        async with self._lock:
            return self.latest_camera_frame

    async def get_camera_frame_history(self, limit: int = 30) -> list[CameraFrameMeta]:
        async with self._lock:
            items = list(self.camera_frame_history)
        return list(reversed(items))[:limit]


# Singleton state instance shared across the app
manager_state = ManagerState()
