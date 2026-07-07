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


class VoiceIntent(str, Enum):
    """The 8 supported voice commands, plus UNKNOWN for unmatched speech."""

    MONITOR_PATIENT = "monitor_patient"
    CHECK_ROOM = "check_room"
    MEDICINE_STATUS = "medicine_status"
    STOCK_STATUS = "stock_status"
    HOSPITAL_REPORT = "hospital_report"
    EMERGENCY = "emergency"
    DOCTOR_ATTENDANCE = "doctor_attendance"
    QUEUE_STATUS = "queue_status"
    UNKNOWN = "unknown"


# ---------------------------------------------------------------------------
# Inbound request schemas (one per agent endpoint)
# ---------------------------------------------------------------------------

class AgentRequest(BaseModel):
    """Generic envelope the Manager forwards to a downstream agent.

    `action` selects which of the agent's REAL endpoints to call (see
    app/action_maps.py) - the Manager has no generic "/execute" endpoint
    to forward to, since none of the downstream agents expose one.
    """

    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    action: str = Field(
        ...,
        description="Downstream action such as list_inventory, dashboard, remind"
    )
    payload: dict[str, Any] = Field(default_factory=dict, description="JSON body (POST) or query params (GET)")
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
    action: Optional[str] = Field(
        default=None,
        description="Optional explicit action override; if omitted the Manager picks a sensible default for the routed agent",
    )
    payload: dict[str, Any] = Field(default_factory=dict)
    priority: int = Field(default=5, ge=1, le=10)


# ---------------------------------------------------------------------------
# Workflow / timeline schemas (Vision -> Operations -> Communication pipeline)
# ---------------------------------------------------------------------------

class TimelineEntry(BaseModel):
    """A single step in a workflow timeline, e.g. '12:05 Vision -> Patient detected'."""

    step: int
    time: str = Field(..., description="HH:MM (24h, UTC) timestamp for display")
    agent: str = Field(..., description="Which agent/component produced this step, e.g. 'vision', 'manager'")
    event: str = Field(..., description="Human readable summary, e.g. 'Patient detected'")
    success: bool = True
    detail: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class WorkflowResult(BaseModel):
    workflow_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "patient-cycle"
    success: bool = True
    timeline: list[TimelineEntry] = Field(default_factory=list)
    vision_result: Optional[dict[str, Any]] = None
    operations_result: Optional[Any] = None
    communication_result: Optional[dict[str, Any]] = None
    summary: str = ""
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Outbound response schemas
# ---------------------------------------------------------------------------

class AgentResponse(BaseModel):
    agent: AgentName
    request_id: str
    success: bool
    status_code: Optional[int] = None
    data: Optional[Any] = None  # some downstream endpoints (e.g. list_inventory) return a JSON array, not an object
    error: Optional[str] = None
    latency_ms: Optional[float] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TaskRecord(BaseModel):
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent: AgentName
    status: TaskStatus = TaskStatus.QUEUED
    request_payload: dict[str, Any] = Field(default_factory=dict)
    result: Optional[Any] = None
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


# ---------------------------------------------------------------------------
# Voice interface schemas
# ---------------------------------------------------------------------------

class VoiceCommandRequest(BaseModel):
    """What the browser-based voice UI sends after it hears the wake word
    and captures a spoken command."""

    transcript: str = Field(..., description="Full recognized speech, including the wake word")
    wake_word_detected: bool = Field(
        default=True, description="Whether the client already confirmed 'Jarvis' was heard"
    )
    metadata: dict[str, Any] = Field(default_factory=dict)


class VoiceCommandResponse(BaseModel):
    """Combined result returned to the voice UI: what was understood, which
    agent handled it, and the text the Communication Agent produced for the
    browser to speak aloud."""

    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    transcript: str
    wake_word_detected: bool
    intent: VoiceIntent
    agent: Optional[AgentName] = None
    task_id: Optional[str] = None
    success: bool
    agent_result: Optional[Any] = None
    speech_text: str
    error: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class SupportedVoiceCommand(BaseModel):
    intent: VoiceIntent
    agent: AgentName
    example_phrases: list[str]