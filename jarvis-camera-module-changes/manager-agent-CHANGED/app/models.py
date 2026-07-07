"""
Pydantic models shared across the Manager Agent.

These schemas describe the SHAPE of orchestration data only
(requests in, responses out, task/log/status records). They intentionally
contain no domain/business logic - that lives in the downstream agents.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AgentName(str, Enum):
    VISION = "vision"
    OPERATIONS = "operations"
    COMMUNICATION = "communication"
    ANALYTICS = "analytics"


class AgentHealthState(str, Enum):
    ONLINE = "online"
    DEGRADED = "degraded"
    OFFLINE = "offline"
    UNKNOWN = "unknown"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class LogLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    DEBUG = "debug"


# ---------------------------------------------------------------------------
# Inbound request schemas (one per agent endpoint)
# ---------------------------------------------------------------------------

class AgentRequest(BaseModel):
    """Generic envelope the Manager forwards to a downstream agent."""

    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    payload: dict[str, Any] = Field(default_factory=dict)
    priority: int = Field(default=5, ge=1, le=10, description="1 = highest priority, 10 = lowest")
    metadata: dict[str, Any] = Field(default_factory=dict)


class VisionRequest(AgentRequest):
    pass


class OperationsRequest(AgentRequest):
    pass


class CommunicationRequest(AgentRequest):
    pass


class AnalyticsRequest(AgentRequest):
    pass


class OrchestrateRequest(BaseModel):
    """Top-level request when the caller doesn't know which agent to hit
    and wants the Manager to decide (rule-based routing)."""

    user_request: str = Field(..., description="Freeform description of what the user wants done")
    payload: dict[str, Any] = Field(default_factory=dict)
    priority: int = Field(default=5, ge=1, le=10)


# ---------------------------------------------------------------------------
# Outbound response schemas
# ---------------------------------------------------------------------------

class AgentResponse(BaseModel):
    agent: AgentName
    request_id: str
    success: bool
    status_code: Optional[int] = None
    data: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    latency_ms: Optional[float] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TaskRecord(BaseModel):
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent: AgentName
    status: TaskStatus = TaskStatus.QUEUED
    request_payload: dict[str, Any] = Field(default_factory=dict)
    result: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    priority: int = 5


class LogEntry(BaseModel):
    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    level: LogLevel
    message: str
    source: str = "manager"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    context: dict[str, Any] = Field(default_factory=dict)


class AgentStatusRecord(BaseModel):
    agent: AgentName
    base_url: str
    state: AgentHealthState = AgentHealthState.UNKNOWN
    last_checked: Optional[datetime] = None
    last_latency_ms: Optional[float] = None
    consecutive_failures: int = 0
    detail: Optional[str] = None


class HealthResponse(BaseModel):
    manager_status: str
    version: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agents: list[AgentStatusRecord]


class DashboardSummary(BaseModel):
    manager_status: str
    total_agents: int
    agents_online: int
    agents_offline: int
    tasks_queued: int
    tasks_running: int
    tasks_completed: int
    tasks_failed: int
    recent_logs: list[LogEntry]
    agent_statuses: list[AgentStatusRecord]
    recent_tasks: list[TaskRecord]
    generated_at: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# Camera module streaming schemas
# ---------------------------------------------------------------------------
# The Camera module (a separate browser client) calls the Vision Agent's
# existing `POST /analyze` endpoint directly for real-time frame analysis.
# The Manager Agent is NOT in that path. It only receives the *result*
# (an already-analyzed frame + its detections) so the dashboard's Camera
# page can display what the Camera module is currently seeing. This is
# push/display plumbing, not vision business logic.

class CameraDetection(BaseModel):
    """A single normalized detection box overlaid on the frame."""

    label: str
    confidence: Optional[float] = None
    bbox: Optional[list[float]] = None  # [x, y, w, h] normalized 0-1 or pixel coords


class CameraFrameIngest(BaseModel):
    """Payload the Camera module pushes after each analyzed frame."""

    frame_base64: str = Field(..., description="Base64-encoded JPEG of the analyzed frame")
    patient_detected: bool = False
    fall_detected: bool = False
    medicine_taken: bool = False
    doctor_present: bool = False
    queue_count: int = 0
    emergency: bool = False
    detections: list[CameraDetection] = Field(default_factory=list)
    source: str = "camera-module"
    captured_at: Optional[datetime] = None


class CameraFrameRecord(BaseModel):
    """What the Manager caches/serves back to the dashboard's Camera page."""

    frame_base64: str
    patient_detected: bool = False
    fall_detected: bool = False
    medicine_taken: bool = False
    doctor_present: bool = False
    queue_count: int = 0
    emergency: bool = False
    detections: list[CameraDetection] = Field(default_factory=list)
    source: str = "camera-module"
    captured_at: Optional[datetime] = None
    received_at: datetime = Field(default_factory=datetime.utcnow)


class CameraFrameMeta(BaseModel):
    """Lightweight history entry (no image bytes) for the activity feed."""

    patient_detected: bool
    fall_detected: bool
    medicine_taken: bool
    doctor_present: bool
    queue_count: int
    emergency: bool
    received_at: datetime
