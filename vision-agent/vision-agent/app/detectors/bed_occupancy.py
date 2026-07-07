"""
Bed Occupancy Detection.

The bed is defined as a configurable rectangular region of interest (ROI)
within the camera frame (see BED_ROI_* in .env). Occupancy is determined
by measuring how much of a detected person's bounding box falls inside
that ROI.

Both the HOG person boxes and the MediaPipe Pose bounding box are checked,
because a person lying flat on a bed is frequently missed by the
upright-pedestrian HOG detector but still resolves well with Pose.
"""

from typing import List, Optional, Tuple

from app.detectors.utils import Box, box_overlap_ratio, relative_roi_to_pixels


def _pose_bbox(pose_landmarks, image_shape) -> Optional[Box]:
    if pose_landmarks is None:
        return None
    h, w = image_shape[0], image_shape[1]
    xs = [p.x * w for p in pose_landmarks]
    ys = [p.y * h for p in pose_landmarks]
    x1, y1 = min(xs), min(ys)
    x2, y2 = max(xs), max(ys)
    return int(x1), int(y1), int(x2 - x1), int(y2 - y1)


def detect_bed_occupancy(
    person_boxes: List[Box],
    pose_landmarks,
    image_shape,
    bed_roi_rel: Tuple[float, float, float, float],
    overlap_threshold: float = 0.35,
) -> Tuple[bool, float]:
    h, w = image_shape[0], image_shape[1]
    bed_box = relative_roi_to_pixels(*bed_roi_rel, frame_w=w, frame_h=h)

    best_overlap = 0.0

    for box in person_boxes:
        ratio = box_overlap_ratio(box, bed_box)
        best_overlap = max(best_overlap, ratio)

    pose_box = _pose_bbox(pose_landmarks, image_shape)
    if pose_box is not None:
        ratio = box_overlap_ratio(pose_box, bed_box)
        best_overlap = max(best_overlap, ratio)

    occupied = best_overlap >= overlap_threshold
    return occupied, round(best_overlap, 3)
