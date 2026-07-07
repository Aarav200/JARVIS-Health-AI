"""
Vision Agent - FastAPI service.

Exposes:
    POST /analyze   -> accepts a camera frame, returns the Health Status JSON
    GET  /health     -> service liveness probe (NOT the patient's health status)
    GET  /            -> service info / capability list
"""

import logging
import time
from datetime import datetime, timezone

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.pipeline import analyze_frame
from app.schemas import ErrorResponse, HealthStatus, ServiceInfo

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger("vision_agent.api")

CAPABILITIES = [
    "patient_detection",
    "fall_detection",
    "bed_occupancy_detection",
    "medicine_intake_detection",
    "queue_counting",
    "doctor_presence_detection",
]

app = FastAPI(
    title="Vision Agent",
    description="Hospital camera-frame analysis service: patient detection, fall detection, "
    "bed occupancy, medicine intake, queue counting and doctor presence.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_UPLOAD_BYTES = settings.max_upload_mb * 1024 * 1024


def verify_api_key(request: Request) -> None:
    """Optional shared-secret auth. Disabled unless VISION_AGENT_API_KEY is set."""
    if not settings.api_key:
        return
    provided = request.headers.get("x-api-key")
    if provided != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key")


@app.get("/", response_model=ServiceInfo, tags=["meta"])
def root():
    return ServiceInfo(
        service="vision-agent",
        version="1.0.0",
        status="running",
        capabilities=CAPABILITIES,
    )


@app.get("/health", tags=["meta"])
def health_check():
    """Liveness/readiness probe for the service process itself."""
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.post(
    "/analyze",
    response_model=HealthStatus,
    responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    tags=["analysis"],
)
async def analyze(
    frame: UploadFile = File(..., description="Camera frame image (jpg/png/bmp/webp)"),
    _: None = Depends(verify_api_key),
):
    """
    Accepts a single camera frame and returns the combined Health Status JSON:

        {
          "patient_detected": true,
          "fall": false,
          "medicine_taken": true,
          "waiting_patients": 15,
          "doctor_present": true,
          "emergency": false
        }
    """
    contents = await frame.read()

    if len(contents) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Max allowed size is {settings.max_upload_mb} MB",
        )

    np_arr = np.frombuffer(contents, dtype=np.uint8)
    image = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    if image is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not decode image. Supported formats: jpg, png, bmp, webp",
        )

    start = time.perf_counter()
    try:
        result = analyze_frame(image)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Frame analysis failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.info("Frame analyzed in %.1f ms -> %s", elapsed_ms, {k: v for k, v in result.items() if k != "details"})

    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return JSONResponse(content=result)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception")
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": str(exc)},
    )
