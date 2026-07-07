"""
Queue Counting.

Counts the number of detected persons who are NOT inside the bed ROI and
NOT inside the doctor's consultation zone. Everyone else visible in the
camera frame (e.g. a waiting room / corridor camera) is assumed to be a
waiting patient.
"""

from typing import List, Tuple

from app.detectors.utils import Box, box_overlap_ratio, relative_roi_to_pixels


def count_waiting_patients(
    person_boxes: List[Box],
    image_shape,
    bed_roi_rel: Tuple[float, float, float, float],
    consultation_zone_rel: Tuple[float, float, float, float],
    exclusion_overlap_threshold: float = 0.3,
) -> int:
    h, w = image_shape[0], image_shape[1]
    bed_box = relative_roi_to_pixels(*bed_roi_rel, frame_w=w, frame_h=h)
    consult_box = relative_roi_to_pixels(*consultation_zone_rel, frame_w=w, frame_h=h)

    waiting = 0
    for box in person_boxes:
        in_bed = box_overlap_ratio(box, bed_box) >= exclusion_overlap_threshold
        in_consult = box_overlap_ratio(box, consult_box) >= exclusion_overlap_threshold
        if not in_bed and not in_consult:
            waiting += 1

    return waiting
