"""
Configuration for the Vision Agent.

All tunable parameters are read from environment variables (see .env.example).
Sensible defaults are provided so the service runs out of the box even
without a .env file present.
"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

# Load variables from a .env file if present (does not override real env vars).
load_dotenv()


def _get_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _get_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    # --- API server ---
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = _get_int("API_PORT", 8001)
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    api_key: str = os.getenv("VISION_AGENT_API_KEY", "")  # optional shared-secret auth
    max_upload_mb: int = _get_int("MAX_UPLOAD_MB", 15)

    # --- Bed ROI (relative coordinates, 0.0 - 1.0, of the camera frame) ---
    bed_roi_x: float = _get_float("BED_ROI_X", 0.30)
    bed_roi_y: float = _get_float("BED_ROI_Y", 0.20)
    bed_roi_w: float = _get_float("BED_ROI_W", 0.45)
    bed_roi_h: float = _get_float("BED_ROI_H", 0.65)
    bed_occupancy_overlap_threshold: float = _get_float("BED_OCCUPANCY_OVERLAP_THRESHOLD", 0.35)

    # --- Consultation zone (where the doctor / attending staff normally stands,
    # used to keep the doctor out of the waiting-queue count) ---
    consultation_zone_x: float = _get_float("CONSULTATION_ZONE_X", 0.0)
    consultation_zone_y: float = _get_float("CONSULTATION_ZONE_Y", 0.0)
    consultation_zone_w: float = _get_float("CONSULTATION_ZONE_W", 0.25)
    consultation_zone_h: float = _get_float("CONSULTATION_ZONE_H", 1.0)

    # --- Fall detection ---
    fall_aspect_ratio_threshold: float = _get_float("FALL_ASPECT_RATIO_THRESHOLD", 1.25)
    fall_angle_threshold_deg: float = _get_float("FALL_ANGLE_THRESHOLD_DEG", 55.0)
    pose_min_visibility: float = _get_float("POSE_MIN_VISIBILITY", 0.5)

    # --- Medicine intake (hand-to-mouth gesture) ---
    medicine_hand_mouth_threshold: float = _get_float("MEDICINE_HAND_MOUTH_THRESHOLD", 0.55)

    # --- Doctor presence (white / light coloured coat heuristic) ---
    doctor_white_color_threshold: float = _get_float("DOCTOR_WHITE_COLOR_THRESHOLD", 0.30)
    doctor_hsv_lower_s: int = _get_int("DOCTOR_HSV_LOWER_S", 0)
    doctor_hsv_upper_s: int = _get_int("DOCTOR_HSV_UPPER_S", 70)
    doctor_hsv_lower_v: int = _get_int("DOCTOR_HSV_LOWER_V", 170)
    doctor_hsv_upper_v: int = _get_int("DOCTOR_HSV_UPPER_V", 255)

    # --- Person / queue detection (HOG people detector) ---
    hog_hit_threshold: float = _get_float("HOG_HIT_THRESHOLD", 0.0)
    hog_win_stride: int = _get_int("HOG_WIN_STRIDE", 8)
    hog_scale: float = _get_float("HOG_SCALE", 1.05)
    hog_min_weight: float = _get_float("HOG_MIN_WEIGHT", 0.35)

    # --- Emergency escalation ---
    emergency_on_fall: bool = _get_bool("EMERGENCY_ON_FALL", True)
    emergency_on_unattended_bed: bool = _get_bool("EMERGENCY_ON_UNATTENDED_BED", False)


settings = Settings()
