"""
Doctor Presence Detection.

Heuristic: clinical staff are commonly identifiable by white / light
coloured coats or scrubs. For every detected person box we crop the
torso region (below the head, above the waist), convert it to HSV, and
measure what fraction of pixels fall in a low-saturation / high-value
("white/light") range. If that fraction clears a configurable threshold
for any detected person, we conclude a doctor is present.

This is intentionally a simple, fast, colour-based heuristic that runs
without any additional model downloads. It can be swapped out for a
trained classifier (e.g. staff-badge or uniform classifier) without
changing the calling contract.
"""

from typing import List, Tuple

import cv2
import numpy as np

from app.detectors.utils import Box


def _torso_crop(image: np.ndarray, box: Box) -> np.ndarray:
    x, y, w, h = box
    frame_h, frame_w = image.shape[:2]

    x = max(0, x)
    y = max(0, y)
    w = min(w, frame_w - x)
    h = min(h, frame_h - y)

    # Torso approximated as the region from 20% to 65% of the box height
    # (skipping the head and skipping the legs/lower body).
    torso_y1 = y + int(0.20 * h)
    torso_y2 = y + int(0.65 * h)
    torso_x1 = x + int(0.10 * w)
    torso_x2 = x + int(0.90 * w)

    torso_y2 = max(torso_y2, torso_y1 + 1)
    torso_x2 = max(torso_x2, torso_x1 + 1)

    return image[torso_y1:torso_y2, torso_x1:torso_x2]


def detect_doctor_presence(
    image: np.ndarray,
    person_boxes: List[Box],
    white_ratio_threshold: float = 0.30,
    hsv_lower_s: int = 0,
    hsv_upper_s: int = 70,
    hsv_lower_v: int = 170,
    hsv_upper_v: int = 255,
) -> Tuple[bool, float]:
    if not person_boxes:
        return False, 0.0

    lower = np.array([0, hsv_lower_s, hsv_lower_v], dtype=np.uint8)
    upper = np.array([179, hsv_upper_s, hsv_upper_v], dtype=np.uint8)

    best_ratio = 0.0
    for box in person_boxes:
        crop = _torso_crop(image, box)
        if crop.size == 0:
            continue

        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, lower, upper)
        ratio = float(cv2.countNonZero(mask)) / float(mask.size)
        best_ratio = max(best_ratio, ratio)

    doctor_present = best_ratio >= white_ratio_threshold
    return doctor_present, round(best_ratio, 3)
