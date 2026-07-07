"""Pydantic response/request models for the Vision Agent API."""

from typing import Optional
from pydantic import BaseModel, Field


class DetectionDetails(BaseModel):
    """Extra diagnostic information, useful for debugging / tuning thresholds."""

    persons_detected: int = Field(..., description="Total number of persons found by the HOG detector")
    pose_landmarks_found: bool = Field(..., description="Whether a full-body pose skeleton was resolved")
    bed_overlap_ratio: float = Field(..., description="Overlap ratio between the main subject and the bed ROI")
    doctor_white_coat_ratio: Optional[float] = Field(
        None, description="Fraction of torso pixels matching a white/light coat colour, for the best doctor candidate"
    )
    fall_torso_angle_deg: Optional[float] = Field(
        None, description="Angle of the torso vector from vertical, in degrees (used for fall detection)"
    )
    fall_aspect_ratio: Optional[float] = Field(
        None, description="Bounding-box width/height ratio of the tracked person (used for fall detection)"
    )
    medicine_hand_mouth_distance: Optional[float] = Field(
        None, description="Normalized distance between the closest hand and the mouth"
    )


class HealthStatus(BaseModel):
    """Health status JSON returned by POST /analyze."""

    patient_detected: bool
    fall: bool
    medicine_taken: bool
    waiting_patients: int
    doctor_present: bool
    emergency: bool
    timestamp: str
    details: DetectionDetails


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None


class ServiceInfo(BaseModel):
    service: str
    version: str
    status: str
    capabilities: list
