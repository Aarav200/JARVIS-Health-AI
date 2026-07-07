"""
Workflow API - the Vision -> Operations -> Communication patient-cycle
pipeline that makes the Manager Agent "the brain" of JARVIS Health AI.

POST /workflow/patient-cycle  -> run one full pipeline pass for a patient
GET  /workflow                 -> recent workflow runs (most recent first)
GET  /workflow/{workflow_id}   -> a single workflow's full timeline
"""

from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.models import WorkflowResult
from app.orchestrator import run_patient_cycle_workflow
from app.state import manager_state

router = APIRouter(prefix="/workflow", tags=["Workflow"])


@router.post(
    "/patient-cycle",
    response_model=WorkflowResult,
    summary="Run the Vision -> Operations -> Communication patient-care pipeline",
)
async def patient_cycle(
    frame: UploadFile = File(..., description="Camera frame image (jpg/png/bmp/webp)"),
    patient_name: str = Form(...),
    phone: str = Form(..., description="E.164 format, e.g. +919876543210"),
    medicine_name: str = Form(...),
    dosage: str = Form(default="1 tablet"),
    scheduled_time: str = Form(default=""),
    phc_id: Optional[int] = Form(default=None),
    language: str = Form(default="en"),
    district: Optional[str] = Form(default=None),
):
    """
    One call that drives the full brain loop:

      1. Vision Agent analyzes the camera frame (patient detected? fall? emergency?)
      2. If a patient is detected (and it's not an emergency), Operations Agent
         is checked for medicine availability.
      3. Communication Agent sends the reminder (or an emergency alert, if the
         Vision Agent flagged a fall/emergency).

    Returns a structured timeline, e.g.:

        12:05 Vision -> Patient detected
        12:05 Operations -> Medicine Available
        12:05 Communication -> Reminder Sent
    """
    contents = await frame.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded frame is empty")

    workflow = await run_patient_cycle_workflow(
        frame_bytes=contents,
        patient_name=patient_name,
        phone=phone,
        medicine_name=medicine_name,
        dosage=dosage,
        scheduled_time=scheduled_time,
        phc_id=phc_id,
        language=language,
        district=district,
    )
    return workflow


@router.get("", response_model=list[WorkflowResult], summary="List recent workflow runs")
async def list_workflows(limit: int = 25):
    return await manager_state.get_recent_workflows(limit=limit)


@router.get("/{workflow_id}", response_model=WorkflowResult, summary="Get a single workflow's timeline")
async def get_workflow(workflow_id: str):
    workflow = await manager_state.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail=f"Workflow '{workflow_id}' not found")
    return workflow
