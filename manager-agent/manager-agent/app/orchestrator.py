"""
Orchestrator - the heart of the Manager Agent.

Responsibilities:
  1. Receive a user/task request (or an autonomous workflow trigger).
  2. Determine which downstream agent(s) should handle it.
  3. Call the real REST endpoint on that agent (see app/clients.py and
     app/action_maps.py - there is no generic "/execute" endpoint on any
     downstream agent).
  4. Combine / normalize the response.
  5. Log every step to a structured timeline.

No image processing, no scheduling logic, no message templating, no
analytics computation lives here - that is the job of the Vision,
Operations, and Communication & Analytics agents respectively. The
Manager is the brain that decides WHO does something and WHEN, never
HOW.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Optional

from app.clients import call_agent_action, call_vision_analyze, check_agent_health
from app.config import get_settings
from app.models import (
    AgentHealthState,
    AgentName,
    AgentResponse,
    LogLevel,
    TaskRecord,
    TaskStatus,
    TimelineEntry,
    WorkflowResult,
)
from app.state import manager_state

settings = get_settings()


# ---------------------------------------------------------------------------
# Rule-based routing (freeform /orchestrate endpoint)
# ---------------------------------------------------------------------------

_ROUTING_KEYWORDS: dict[AgentName, tuple[str, ...]] = {
    AgentName.OPERATIONS: (
        "schedule", "shift", "staffing", "room", "bed", "inventory",
        "supply", "restock", "assign", "roster", "attendance", "equipment",
        "medicine stock", "phc",
    ),
    AgentName.COMMUNICATION: (
        "notify", "message", "email", "sms", "call", "alert", "reminder",
        "page", "contact", "announcement", "emergency",
    ),
    AgentName.ANALYTICS: (
        "report", "trend", "predict", "forecast", "statistic", "analyze",
        "analytics", "dashboard metric", "kpi", "insight", "district",
    ),
}

# Sensible default action per agent when the caller doesn't specify one.
_DEFAULT_ACTIONS: dict[AgentName, str] = {
    AgentName.OPERATIONS: "dashboard",
    AgentName.COMMUNICATION: "remind",
    AgentName.ANALYTICS: "forecast",
}


def determine_agent(user_request: str) -> AgentName:
    """Rule-based classifier deciding which agent should handle a request.

    Vision is intentionally excluded from freeform routing - it requires a
    binary camera frame, not a text/JSON payload, so it is only reachable
    via its dedicated multipart endpoint or the patient-cycle workflow.

    Falls back to Operations (the general-purpose hospital-ops agent) if
    no keyword matches, since most ambiguous admin requests land there.
    """

    text = user_request.lower()
    scores: dict[AgentName, int] = {agent: 0 for agent in _ROUTING_KEYWORDS}

    for agent, keywords in _ROUTING_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                scores[agent] += 1

    best_agent = max(scores, key=lambda a: scores[a])
    if scores[best_agent] == 0:
        return AgentName.OPERATIONS
    return best_agent


# ---------------------------------------------------------------------------
# Core dispatch used by both direct endpoints (/operations, /communication,
# /analytics) and the auto-routed /orchestrate endpoint
# ---------------------------------------------------------------------------

async def dispatch_to_agent(
    agent: AgentName,
    action: str,
    payload: dict[str, Any],
    priority: int = 5,
    metadata: Optional[dict[str, Any]] = None,
) -> tuple[TaskRecord, AgentResponse]:
    """Create a tracked task, call the agent's real endpoint for `action`,
    record the outcome, log it."""

    task = TaskRecord(
        agent=agent, request_payload={"action": action, "payload": payload}, priority=priority
    )
    await manager_state.enqueue_task(task)
    await manager_state.add_log(
        LogLevel.INFO,
        f"Task {task.task_id} queued for {agent.value} agent (action={action})",
        context={"task_id": task.task_id, "agent": agent.value, "action": action},
    )

    queued_task = await manager_state.task_queue.get()
    await manager_state.mark_running(queued_task)
    await manager_state.add_log(
        LogLevel.INFO,
        f"Task {queued_task.task_id} dispatched to {agent.value} agent",
        context={"task_id": queued_task.task_id},
    )

    response = await call_agent_action(
        agent=agent, request_id=queued_task.task_id, action=action, payload=payload
    )

    if response.success:
        await manager_state.mark_completed(queued_task, response.data or {})
        await manager_state.add_log(
            LogLevel.INFO,
            f"Task {queued_task.task_id} completed by {agent.value} agent "
            f"in {response.latency_ms}ms",
            context={"task_id": queued_task.task_id, "latency_ms": response.latency_ms},
        )
    else:
        await manager_state.mark_failed(queued_task, response.error or "Unknown error")
        await manager_state.add_log(
            LogLevel.ERROR,
            f"Task {queued_task.task_id} failed on {agent.value} agent: {response.error}",
            context={"task_id": queued_task.task_id},
        )

    manager_state.task_queue.task_done()
    return queued_task, response


async def orchestrate_freeform_request(
    user_request: str, payload: dict[str, Any], priority: int = 5, action: Optional[str] = None
) -> dict[str, Any]:
    """Auto-route a freeform request to the correct agent and return the
    combined final JSON response."""

    agent = determine_agent(user_request)
    resolved_action = action or _DEFAULT_ACTIONS[agent]
    await manager_state.add_log(
        LogLevel.INFO,
        f"Routed request to {agent.value} agent (action={resolved_action}) based on content analysis",
        context={"user_request": user_request},
    )

    task, response = await dispatch_to_agent(
        agent=agent,
        action=resolved_action,
        payload=payload,
        priority=priority,
        metadata={"original_request": user_request},
    )

    return combine_response(task, response, routed_by="manager-auto-routing")


def combine_response(
    task: TaskRecord, response: AgentResponse, routed_by: str
) -> dict[str, Any]:
    """Combine task + agent response into the final unified JSON contract."""

    return {
        "task_id": task.task_id,
        "agent": response.agent.value,
        "status": task.status.value,
        "success": response.success,
        "result": response.data if response.success else None,
        "error": response.error if not response.success else None,
        "latency_ms": response.latency_ms,
        "routed_by": routed_by,
        "created_at": task.created_at.isoformat(),
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
    }


# ---------------------------------------------------------------------------
# Health polling across all agents (single pass + continuous heartbeat)
# ---------------------------------------------------------------------------

async def refresh_all_agent_statuses() -> None:
    """Concurrently ping every downstream agent's /health endpoint and
    update the shared state cache. Safe to call on a schedule or on demand."""

    async def _check(agent: AgentName) -> None:
        previous = await manager_state.get_agent_status(agent)
        healthy, latency_ms, detail = await check_agent_health(agent)
        if healthy:
            state = AgentHealthState.ONLINE
        else:
            state = (
                AgentHealthState.DEGRADED
                if previous.consecutive_failures < 2
                else AgentHealthState.OFFLINE
            )
        await manager_state.update_agent_status(agent, state, latency_ms, detail)

        # Auto-reconnect / recovery logging: only log on state transitions,
        # not on every heartbeat tick, to keep logs signal-heavy.
        if previous.state != AgentHealthState.ONLINE and state == AgentHealthState.ONLINE:
            await manager_state.add_log(
                LogLevel.INFO,
                f"{agent.value} agent reconnected (auto-recovered) - now online",
                source="manager.heartbeat",
                context={"agent": agent.value, "latency_ms": latency_ms},
            )
        elif previous.state == AgentHealthState.ONLINE and state != AgentHealthState.ONLINE:
            await manager_state.add_log(
                LogLevel.WARNING,
                f"{agent.value} agent went {state.value}: {detail}",
                source="manager.heartbeat",
                context={"agent": agent.value},
            )

    await asyncio.gather(*(_check(agent) for agent in AgentName))


async def heartbeat_loop() -> None:
    """Continuously poll every agent's health on a fixed interval, forever,
    until cancelled. This is what gives the Manager its "continuously
    checks every agent" behavior, rather than a one-shot startup check."""

    await manager_state.add_log(
        LogLevel.INFO,
        f"Heartbeat monitor started (interval={settings.heartbeat_interval_seconds}s)",
        source="manager.heartbeat",
    )
    try:
        while True:
            try:
                await refresh_all_agent_statuses()
            except Exception as exc:  # heartbeat must never die
                await manager_state.add_log(
                    LogLevel.ERROR,
                    f"Heartbeat check failed unexpectedly: {exc}",
                    source="manager.heartbeat",
                )
            await asyncio.sleep(settings.heartbeat_interval_seconds)
    except asyncio.CancelledError:
        await manager_state.add_log(
            LogLevel.INFO, "Heartbeat monitor stopped", source="manager.heartbeat"
        )
        raise


# ---------------------------------------------------------------------------
# Vision -> Operations -> Communication patient-cycle workflow
# ---------------------------------------------------------------------------

def _now_hhmm() -> str:
    return datetime.utcnow().strftime("%H:%M")


async def _timeline_step(
    timeline: list[TimelineEntry], agent: str, event: str, success: bool = True, detail: Optional[dict] = None
) -> TimelineEntry:
    entry = TimelineEntry(
        step=len(timeline) + 1,
        time=_now_hhmm(),
        agent=agent,
        event=event,
        success=success,
        detail=detail or {},
    )
    timeline.append(entry)
    level = LogLevel.INFO if success else LogLevel.WARNING
    await manager_state.add_log(
        level, f"[{entry.time}] {agent} -> {event}", source="manager.workflow",
        context={"step": entry.step, "agent": agent},
    )
    return entry


async def run_patient_cycle_workflow(
    frame_bytes: bytes,
    patient_name: str,
    phone: str,
    medicine_name: str,
    dosage: str = "1 tablet",
    scheduled_time: str = "",
    phc_id: Optional[int] = None,
    language: str = "en",
    district: Optional[str] = None,
) -> WorkflowResult:
    """Run the full Vision -> Operations -> Communication pipeline for one
    patient-care cycle, producing a structured timeline exactly like:

        12:05 Vision -> Patient detected
        12:05 Operations -> Medicine Available
        12:05 Communication -> Reminder Sent
    """

    timeline: list[TimelineEntry] = []
    workflow = WorkflowResult(name="patient-cycle")

    await manager_state.add_log(
        LogLevel.INFO,
        f"Workflow {workflow.workflow_id} started for patient '{patient_name}'",
        source="manager.workflow",
        context={"workflow_id": workflow.workflow_id},
    )

    # --- Step 1: Vision ---------------------------------------------------
    vision_response = await call_vision_analyze(request_id=workflow.workflow_id, frame_bytes=frame_bytes)
    workflow.vision_result = vision_response.data

    if not vision_response.success:
        await _timeline_step(timeline, "vision", f"Analysis failed: {vision_response.error}", success=False)
        workflow.timeline = timeline
        workflow.success = False
        workflow.summary = "Workflow aborted: Vision Agent unreachable or errored."
        workflow.completed_at = datetime.utcnow()
        await manager_state.save_workflow(workflow)
        return workflow

    vdata = vision_response.data or {}
    patient_detected = bool(vdata.get("patient_detected"))
    fall = bool(vdata.get("fall"))
    emergency = bool(vdata.get("emergency"))
    medicine_taken = bool(vdata.get("medicine_taken"))
    doctor_present = bool(vdata.get("doctor_present"))
    waiting_patients = vdata.get("waiting_patients")

    if not patient_detected:
        await _timeline_step(timeline, "vision", "No patient detected", success=True, detail=vdata)
        workflow.timeline = timeline
        workflow.success = True
        workflow.summary = "No patient detected in frame; workflow ended after Vision step."
        workflow.completed_at = datetime.utcnow()
        await manager_state.save_workflow(workflow)
        return workflow

    await _timeline_step(timeline, "vision", "Patient detected", success=True, detail=vdata)

    # --- Emergency branch: skip straight to Communication escalation ------
    if fall or emergency:
        await _timeline_step(
            timeline, "vision", "Emergency condition detected (fall/emergency flag)", success=True, detail=vdata
        )
        comm_payload = {
            "patient_name": patient_name,
            "phone": phone,
            "reason": "Fall detected by Vision Agent" if fall else "Emergency flagged by Vision Agent",
            "district": district,
            "escalate_call": True,
        }
        comm_response = await call_agent_action(
            AgentName.COMMUNICATION, workflow.workflow_id, "emergency", comm_payload
        )
        workflow.communication_result = comm_response.data
        if comm_response.success:
            await _timeline_step(timeline, "communication", "Emergency alert sent", success=True, detail=comm_response.data)
            workflow.success = True
            workflow.summary = "Emergency detected and escalated via Communication Agent."
        else:
            await _timeline_step(
                timeline, "communication", f"Emergency alert failed: {comm_response.error}", success=False
            )
            workflow.success = False
            workflow.summary = "Emergency detected but Communication Agent failed to send the alert."
        workflow.timeline = timeline
        workflow.completed_at = datetime.utcnow()
        await manager_state.save_workflow(workflow)
        return workflow

    # --- Step 2: Operations (check medicine availability) -----------------
    ops_params: dict[str, Any] = {"medicine_name": medicine_name}
    if phc_id is not None:
        ops_params["phc_id"] = phc_id

    ops_response = await call_agent_action(
        AgentName.OPERATIONS, workflow.workflow_id, "list_inventory", ops_params
    )
    workflow.operations_result = ops_response.data

    medicine_available = False
    if ops_response.success:
        items = ops_response.data if isinstance(ops_response.data, list) else ops_response.data.get("items", []) if isinstance(ops_response.data, dict) else []
        # inventory endpoint returns a list of InventoryOut records
        if isinstance(ops_response.data, list):
            items = ops_response.data
        for item in items or []:
            if isinstance(item, dict) and item.get("quantity", 0) > 0 and not item.get("is_low_stock", False):
                medicine_available = True
                break
        if items and not medicine_available:
            # medicine exists but is low/out of stock
            await _timeline_step(
                timeline, "operations", "Medicine Low/Out of Stock", success=True, detail={"items": items}
            )
        elif medicine_available:
            await _timeline_step(
                timeline, "operations", "Medicine Available", success=True, detail={"items": items}
            )
        else:
            await _timeline_step(
                timeline, "operations", "No inventory record found for this medicine", success=True, detail={}
            )
    else:
        await _timeline_step(
            timeline, "operations", f"Inventory check failed: {ops_response.error}", success=False
        )

    # --- Step 3: Communication (send reminder) -----------------------------
    comm_payload = {
        "patient_name": patient_name,
        "phone": phone,
        "medicine_name": medicine_name,
        "dosage": dosage,
        "scheduled_time": scheduled_time,
        "channel": "auto",
        "language": language,
        "district": district,
    }
    comm_response = await call_agent_action(AgentName.COMMUNICATION, workflow.workflow_id, "remind", comm_payload)
    workflow.communication_result = comm_response.data

    if comm_response.success:
        await _timeline_step(timeline, "communication", "Reminder Sent", success=True, detail=comm_response.data)
        workflow.success = True
        workflow.summary = "Patient detected, medicine checked, reminder sent successfully."
    else:
        await _timeline_step(
            timeline, "communication", f"Reminder failed: {comm_response.error}", success=False
        )
        workflow.success = False
        workflow.summary = "Patient detected and medicine checked, but the reminder could not be sent."

    workflow.timeline = timeline
    workflow.completed_at = datetime.utcnow()
    await manager_state.save_workflow(workflow)
    return workflow
