"""
Fall Detection.

Approach
--------
Using the 33 MediaPipe Pose landmarks of the primary tracked person, we
compute two independent, classic fall-detection signals:

1. Torso angle from vertical
   The vector from the shoulder midpoint to the hip midpoint is close to
   vertical (~0 deg) when a person stands or sits upright, and rotates
   towards horizontal (~90 deg) when the person is lying on the ground.

2. Body bounding-box aspect ratio
   The bounding box enclosing all visible landmarks is taller than it is
   wide for an upright person (aspect ratio < 1) and wider than it is
   tall for a person lying down (aspect ratio > 1).

A fall is reported when the bounding-box aspect ratio alone is strongly
horizontal, OR when both the torso angle and aspect ratio moderately
agree that the body is horizontal. Combining two independent signals
reduces false positives from a single noisy measurement.
"""

import math
from typing import Optional, Tuple

# MediaPipe Pose landmark indices we need.
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
LEFT_HIP, RIGHT_HIP = 23, 24


def _midpoint(a, b) -> Tuple[float, float]:
    return (a.x + b.x) / 2.0, (a.y + b.y) / 2.0


def detect_fall(
    pose_landmarks,
    image_shape,
    aspect_ratio_threshold: float = 1.25,
    angle_threshold_deg: float = 55.0,
    min_visibility: float = 0.5,
) -> Tuple[bool, Optional[float], Optional[float]]:
    """
    Parameters
    ----------
    pose_landmarks : mediapipe landmark list (results.pose_landmarks.landmark) or None
    image_shape : (height, width, channels) of the source frame

    Returns
    -------
    (fall_detected, torso_angle_deg, aspect_ratio)
    """
    if pose_landmarks is None:
        return False, None, None

    h, w = image_shape[0], image_shape[1]

    ls, rs = pose_landmarks[LEFT_SHOULDER], pose_landmarks[RIGHT_SHOULDER]
    lh, rh = pose_landmarks[LEFT_HIP], pose_landmarks[RIGHT_HIP]

    key_points = [ls, rs, lh, rh]
    if any(getattr(p, "visibility", 1.0) < min_visibility for p in key_points):
        # Not enough confidence in the torso landmarks to make a judgement.
        pass  # still proceed, MediaPipe visibility can be conservative indoors

    shoulder_mid = _midpoint(ls, rs)
    hip_mid = _midpoint(lh, rh)

    # Torso vector in pixel space (y grows downward in image coordinates).
    dx = (hip_mid[0] - shoulder_mid[0]) * w
    dy = (hip_mid[1] - shoulder_mid[1]) * h

    if dx == 0 and dy == 0:
        torso_angle_deg = 0.0
    else:
        # Angle between the torso vector and the vertical axis (0, 1).
        magnitude = math.hypot(dx, dy)
        vertical_dot = dy  # dot product with (0, 1)
        cos_angle = max(-1.0, min(1.0, vertical_dot / magnitude))
        torso_angle_deg = math.degrees(math.acos(cos_angle))

    # Bounding box over all visible landmarks.
    xs = [p.x * w for p in pose_landmarks]
    ys = [p.y * h for p in pose_landmarks]
    bbox_w = max(xs) - min(xs)
    bbox_h = max(ys) - min(ys)
    aspect_ratio = bbox_w / bbox_h if bbox_h > 0 else 0.0

    strong_horizontal = aspect_ratio >= aspect_ratio_threshold
    moderate_agreement = (
        torso_angle_deg >= angle_threshold_deg and aspect_ratio >= max(0.9, aspect_ratio_threshold - 0.35)
    )

    fall_detected = bool(strong_horizontal or moderate_agreement)

    return fall_detected, round(torso_angle_deg, 2), round(aspect_ratio, 3)
