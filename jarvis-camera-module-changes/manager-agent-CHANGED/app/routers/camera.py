"""
Camera streaming endpoints.

IMPORTANT — scope of this router:
The Camera module (a separate browser client) captures webcam frames and
calls the Vision Agent's existing `POST /analyze` endpoint *directly* to
get detections. The Manager Agent is never in that analysis path and
never touches Vision Agent logic.

This router only exists so the already-analyzed frame can be *displayed*
on the Manager's dashboard (the "Camera" page). It is push/cache/serve
plumbing:

  POST /camera/frame   - Camera module pushes the latest analyzed frame
  GET  /camera/latest  - Dashboard polls this to render the Camera page
  GET  /camera/history - Bounded recent detection history (no image bytes)
"""

from fastapi import APIRouter, HTTPException

from app.config import get_settings
from app.models import CameraFrameIngest, CameraFrameMeta, CameraFrameRecord
from app.state import manager_state

settings = get_settings()

router = APIRouter(prefix="/camera", tags=["Camera"])


@router.post(
    "/frame",
    response_model=CameraFrameRecord,
    summary="Push the latest analyzed camera frame (from the Camera module)",
)
async def ingest_camera_frame(frame: CameraFrameIngest):
    # Base64 payloads are ~4/3 the size of the raw bytes; this is a coarse
    # but effective guard against an oversized/misbehaving client.
    approx_bytes = len(frame.frame_base64) * 3 // 4
    if approx_bytes > settings.camera_frame_max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Frame too large ({approx_bytes} bytes > "
                    f"{settings.camera_frame_max_bytes} byte limit).",
        )

    record = CameraFrameRecord(**frame.model_dump())
    await manager_state.set_latest_camera_frame(record)

    if frame.emergency:
        from app.models import LogLevel

        await manager_state.add_log(
            LogLevel.WARNING,
            "Camera module reported an EMERGENCY detection.",
            source="camera-module",
            context={
                "queue_count": frame.queue_count,
                "fall_detected": frame.fall_detected,
            },
        )

    return record


@router.get(
    "/latest",
    response_model=CameraFrameRecord,
    summary="Fetch the latest analyzed camera frame for the dashboard",
)
async def get_latest_camera_frame():
    record = await manager_state.get_latest_camera_frame()
    if record is None:
        raise HTTPException(status_code=404, detail="No camera frame received yet.")
    return record


@router.get(
    "/history",
    response_model=list[CameraFrameMeta],
    summary="Recent camera detection history (metadata only, no image bytes)",
)
async def get_camera_history(limit: int = 30):
    return await manager_state.get_camera_frame_history(limit=limit)
