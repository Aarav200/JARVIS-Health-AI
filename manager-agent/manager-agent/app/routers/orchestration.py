"""
Orchestration endpoints - the downstream agent gateways plus a freeform
auto-routing endpoint.

POST /vision           -> forwards a camera frame (multipart) to the Vision Agent
POST /operations       -> forwards an {action, payload} envelope to the Operations Agent
POST /communication    -> forwards an {action, payload} envelope to the Communication Agent
POST /analytics        -> forwards an {action, payload} envelope to the Analytics Agent
POST /orchestrate      -> Manager decides which agent should handle it

Each endpoint does the SAME thing structurally: build a task, call the
matching downstream agent's REAL endpoint (see app/action_maps.py), combine
and return the response. The Manager never inspects or transforms domain
data - it just relays it.
"""

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models import (
    AgentName,
    AnalyticsRequest,
    CommunicationRequest,
    OperationsRequest,
    OrchestrateRequest,
)
from app.orchestrator import combine_response, dispatch_to_agent, orchestrate_freeform_request
from app.clients import call_vision_analyze
from app.state import manager_state
from app.models import LogLevel, TaskRecord

router = APIRouter(tags=["Orchestration"])


@router.post("/vision", summary="Send a camera frame to the Vision Agent")
async def route_to_vision(frame: UploadFile = File(..., description="Camera frame image (jpg/png/bmp/webp)")):
    contents = await frame.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    task = TaskRecord(
        agent=AgentName.VISION,
        request_payload={"filename": frame.filename, "size_bytes": len(contents)},
    )
    await manager_state.enqueue_task(task)
    queued_task = await manager_state.task_queue.get()
    await manager_state.mark_running(queued_task)
    await manager_state.add_log(
        LogLevel.INFO,
        f"Task {queued_task.task_id} dispatched to vision agent",
        context={"task_id": queued_task.task_id},
    )

    response = await call_vision_analyze(
        request_id=queued_task.task_id,
        frame_bytes=contents,
        filename=frame.filename or "frame.jpg",
        content_type=frame.content_type or "image/jpeg",
    )

    if response.success:
        await manager_state.mark_completed(queued_task, response.data or {})
    else:
        await manager_state.mark_failed(queued_task, response.error or "Unknown error")
    manager_state.task_queue.task_done()

    result = combine_response(queued_task, response, routed_by="manager-direct")
    if not response.success:
        raise HTTPException(status_code=502, detail=result)
    return result


@router.post("/operations", summary="Route an action to the Operations Agent")
async def route_to_operations(request: OperationsRequest):
    task, response = await dispatch_to_agent(
        agent=AgentName.OPERATIONS,
        action=request.action,
        payload=request.payload,
        priority=request.priority,
        metadata=request.metadata,
    )
    result = combine_response(task, response, routed_by="manager-direct")
    if not response.success:
        raise HTTPException(status_code=502, detail=result)
    return result


@router.post("/communication", summary="Route an action to the Communication Agent")
async def route_to_communication(request: CommunicationRequest):
    task, response = await dispatch_to_agent(
        agent=AgentName.COMMUNICATION,
        action=request.action,
        payload=request.payload,
        priority=request.priority,
        metadata=request.metadata,
    )
    result = combine_response(task, response, routed_by="manager-direct")
    if not response.success:
        raise HTTPException(status_code=502, detail=result)
    return result


@router.post("/analytics", summary="Route an action to the Analytics Agent")
async def route_to_analytics(request: AnalyticsRequest):
    task, response = await dispatch_to_agent(
        agent=AgentName.ANALYTICS,
        action=request.action,
        payload=request.payload,
        priority=request.priority,
        metadata=request.metadata,
    )
    result = combine_response(task, response, routed_by="manager-direct")
    if not response.success:
        raise HTTPException(status_code=502, detail=result)
    return result


@router.post(
    "/orchestrate",
    summary="Let the Manager decide which agent should handle this request",
)
async def orchestrate(request: OrchestrateRequest):
    result = await orchestrate_freeform_request(
        user_request=request.user_request,
        payload=request.payload,
        priority=request.priority,
        action=request.action,
    )
    if not result["success"]:
        raise HTTPException(status_code=502, detail=result)
    return result
