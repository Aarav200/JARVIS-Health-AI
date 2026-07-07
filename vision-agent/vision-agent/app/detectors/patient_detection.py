"""
Patient Detection.

A patient is considered "detected" when at least one person is present in
the frame, corroborated by either:
  1. An HOG pedestrian bounding box, or
  2. A resolved MediaPipe Pose skeleton (useful when the person is lying
     down / partially occluded, where the upright-pedestrian HOG model
     often fails).
"""

from typing import List, Optional

from app.detectors.utils import Box


def is_patient_detected(person_boxes: List[Box], pose_landmarks: Optional[object]) -> bool:
    if len(person_boxes) > 0:
        return True
    if pose_landmarks is not None:
        return True
    return False
