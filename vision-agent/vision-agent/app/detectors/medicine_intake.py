"""
Medicine Intake Detection.

Approach
--------
We look for a hand-to-mouth gesture: MediaPipe Face Mesh gives the mouth
centre (midpoint of the upper/lower inner-lip landmarks 13 and 14), and
MediaPipe Hands gives fingertip positions for every hand in frame. If any
hand's fingertip cluster is close enough to the mouth (normalized by the
size of the face, so it works regardless of the person's distance from
the camera), we report that medicine/food is being brought to the mouth.

This is a single-frame proxy for intake; for production use this should
be combined with temporal smoothing across a short clip (a few
consecutive frames) to avoid false positives from a hand simply passing
near the face.
"""

from typing import List, Optional, Tuple

from app.detectors.utils import euclidean

UPPER_LIP, LOWER_LIP = 13, 14
FINGER_TIP_IDS = (4, 8, 12)  # thumb, index, middle


def _face_mouth_and_scale(face_landmarks, image_shape) -> Optional[Tuple[Tuple[float, float], float]]:
    h, w = image_shape[0], image_shape[1]
    xs = [p.x * w for p in face_landmarks]
    ys = [p.y * h for p in face_landmarks]
    face_diag = ((max(xs) - min(xs)) ** 2 + (max(ys) - min(ys)) ** 2) ** 0.5
    if face_diag <= 0:
        return None

    upper = face_landmarks[UPPER_LIP]
    lower = face_landmarks[LOWER_LIP]
    mouth = ((upper.x + lower.x) / 2.0 * w, (upper.y + lower.y) / 2.0 * h)
    return mouth, face_diag


def detect_medicine_intake(
    multi_hand_landmarks: Optional[List],
    face_landmarks: Optional[List],
    image_shape,
    threshold: float = 0.55,
) -> Tuple[bool, Optional[float]]:
    if not multi_hand_landmarks or face_landmarks is None:
        return False, None

    mouth_scale = _face_mouth_and_scale(face_landmarks, image_shape)
    if mouth_scale is None:
        return False, None
    mouth, face_diag = mouth_scale

    h, w = image_shape[0], image_shape[1]
    best_normalized_distance = None

    for hand_landmarks in multi_hand_landmarks:
        tips_x = [hand_landmarks[i].x * w for i in FINGER_TIP_IDS]
        tips_y = [hand_landmarks[i].y * h for i in FINGER_TIP_IDS]
        tip_center = (sum(tips_x) / len(tips_x), sum(tips_y) / len(tips_y))

        distance = euclidean(tip_center, mouth)
        normalized = distance / face_diag

        if best_normalized_distance is None or normalized < best_normalized_distance:
            best_normalized_distance = normalized

    medicine_taken = best_normalized_distance is not None and best_normalized_distance <= threshold
    rounded = round(best_normalized_distance, 3) if best_normalized_distance is not None else None
    return medicine_taken, rounded
