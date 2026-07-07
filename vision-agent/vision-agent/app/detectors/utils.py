"""
Shared low-level helpers used by every detector:

- Person bounding-box detection via OpenCV's built-in HOG + SVM pedestrian detector
  (no external model download required).
- Geometry helpers: rectangle overlap ratio, relative-ROI -> pixel conversion.
"""

import math
from typing import List, Tuple

import cv2
import numpy as np

Box = Tuple[int, int, int, int]  # x, y, w, h in pixel coordinates

# A single shared HOG descriptor instance. cv2.HOGDescriptor objects are
# cheap to reuse across calls and are safe for the serialized (locked) access
# pattern used by the pipeline.
_hog = cv2.HOGDescriptor()
_hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())


def detect_people(
    image: np.ndarray,
    hit_threshold: float = 0.0,
    win_stride: int = 8,
    scale: float = 1.05,
    min_weight: float = 0.35,
) -> List[Box]:
    """
    Detect upright persons in a BGR frame using HOG + linear SVM.

    Returns a list of (x, y, w, h) boxes in pixel coordinates, already
    filtered by detection weight and passed through non-max suppression.
    """
    h, w = image.shape[:2]

    # HOG is trained on 64x128 windows; heavily downscale very large frames
    # for speed while keeping enough resolution for detection.
    scale_factor = 1.0
    max_dim = 800
    if max(h, w) > max_dim:
        scale_factor = max_dim / float(max(h, w))
        resized = cv2.resize(image, (int(w * scale_factor), int(h * scale_factor)))
    else:
        resized = image

    gray_or_color = resized
    rects, weights = _hog.detectMultiScale(
        gray_or_color,
        hitThreshold=hit_threshold,
        winStride=(win_stride, win_stride),
        padding=(8, 8),
        scale=scale,
    )

    boxes: List[Box] = []
    kept_weights: List[float] = []
    for (x, y, bw, bh), weight in zip(rects, weights):
        if float(weight) < min_weight:
            continue
        boxes.append((x, y, bw, bh))
        kept_weights.append(float(weight))

    if not boxes:
        return []

    # Non-max suppression to collapse overlapping detections of the same person.
    rects_for_nms = np.array([[x, y, x + bw, y + bh] for (x, y, bw, bh) in boxes])
    indices = cv2.dnn.NMSBoxes(
        bboxes=[[int(x), int(y), int(bw), int(bh)] for (x, y, bw, bh) in boxes],
        scores=kept_weights,
        score_threshold=min_weight,
        nms_threshold=0.4,
    )

    final_boxes: List[Box] = []
    if len(indices) > 0:
        for i in np.array(indices).flatten():
            x, y, bw, bh = boxes[i]
            final_boxes.append((x, y, bw, bh))
    else:
        final_boxes = boxes

    # Rescale boxes back to original image coordinates.
    if scale_factor != 1.0:
        final_boxes = [
            (
                int(x / scale_factor),
                int(y / scale_factor),
                int(bw / scale_factor),
                int(bh / scale_factor),
            )
            for (x, y, bw, bh) in final_boxes
        ]

    return final_boxes


def relative_roi_to_pixels(rel_x: float, rel_y: float, rel_w: float, rel_h: float, frame_w: int, frame_h: int) -> Box:
    """Convert a relative ROI (0-1 fractions of frame size) into pixel coordinates."""
    x = int(rel_x * frame_w)
    y = int(rel_y * frame_h)
    w = int(rel_w * frame_w)
    h = int(rel_h * frame_h)
    return x, y, w, h


def box_overlap_ratio(box_a: Box, box_b: Box) -> float:
    """
    Ratio of intersection area to the area of box_a.
    Returns 0.0 if there is no overlap or box_a has zero area.
    """
    ax, ay, aw, ah = box_a
    bx, by, bw, bh = box_b

    ax2, ay2 = ax + aw, ay + ah
    bx2, by2 = bx + bw, by + bh

    inter_x1 = max(ax, bx)
    inter_y1 = max(ay, by)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)

    inter_w = max(0, inter_x2 - inter_x1)
    inter_h = max(0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h

    area_a = aw * ah
    if area_a <= 0:
        return 0.0

    return inter_area / float(area_a)


def point_in_box(point: Tuple[float, float], box: Box) -> bool:
    px, py = point
    x, y, w, h = box
    return x <= px <= (x + w) and y <= py <= (y + h)


def euclidean(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])
