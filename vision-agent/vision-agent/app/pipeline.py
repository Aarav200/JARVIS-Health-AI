"""
Vision pipeline: takes a single BGR camera frame and runs every detector,
then assembles the combined Health Status JSON described in the spec.

MediaPipe solution graphs (Pose, Hands, FaceMesh) are expensive to
construct, so a single instance of each is created at import time and
reused for every request. MediaPipe's Python graphs are not guaranteed
to be safe for concurrent invocation from multiple threads, so all
inference calls are serialized behind a single lock. This keeps the
service correct under FastAPI's threadpool-backed sync endpoints at a
small throughput cost, appropriate for a monitoring camera whose frames
arrive far slower than the model can process them.
"""

import logging
import threading
from typing import Optional

import cv2
import mediapipe as mp
import numpy as np

from app.config import settings
from app.detectors.bed_occupancy import detect_bed_occupancy
from app.detectors.doctor_presence import detect_doctor_presence
from app.detectors.fall_detection import detect_fall
from app.detectors.medicine_intake import detect_medicine_intake
from app.detectors.patient_detection import is_patient_detected
from app.detectors.queue_counting import count_waiting_patients
from app.detectors.utils import detect_people

logger = logging.getLogger("vision_agent.pipeline")

_mp_pose = mp.solutions.pose.Pose(
    static_image_mode=True,
    model_complexity=1,
    enable_segmentation=False,
    min_detection_confidence=0.5,
)
_mp_hands = mp.solutions.hands.Hands(
    static_image_mode=True,
    max_num_hands=4,
    min_detection_confidence=0.5,
)
_mp_face_mesh = mp.solutions.face_mesh.FaceMesh(
    static_image_mode=True,
    max_num_faces=1,
    refine_landmarks=False,
    min_detection_confidence=0.5,
)

_inference_lock = threading.Lock()


def _bed_roi_rel():
    return (settings.bed_roi_x, settings.bed_roi_y, settings.bed_roi_w, settings.bed_roi_h)


def _consultation_zone_rel():
    return (
        settings.consultation_zone_x,
        settings.consultation_zone_y,
        settings.consultation_zone_w,
        settings.consultation_zone_h,
    )


def analyze_frame(image: np.ndarray) -> dict:
    """
    Run the full detector suite on a single BGR frame (as decoded by OpenCV)
    and return the combined Health Status JSON as a plain dict.
    """
    if image is None or image.size == 0:
        raise ValueError("Empty or undecodable image")

    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    image_shape = image.shape

    with _inference_lock:
        person_boxes = detect_people(
            image,
            hit_threshold=settings.hog_hit_threshold,
            win_stride=settings.hog_win_stride,
            scale=settings.hog_scale,
            min_weight=settings.hog_min_weight,
        )

        pose_result = _mp_pose.process(rgb)
        pose_landmarks = pose_result.pose_landmarks.landmark if pose_result.pose_landmarks else None

        hands_result = _mp_hands.process(rgb)
        multi_hand_landmarks = (
            [h.landmark for h in hands_result.multi_hand_landmarks]
            if hands_result.multi_hand_landmarks
            else None
        )

        face_result = _mp_face_mesh.process(rgb)
        face_landmarks: Optional[list] = None
        if face_result.multi_face_landmarks:
            face_landmarks = face_result.multi_face_landmarks[0].landmark

    patient_detected = is_patient_detected(person_boxes, pose_landmarks)

    fall, torso_angle_deg, fall_aspect_ratio = detect_fall(
        pose_landmarks,
        image_shape,
        aspect_ratio_threshold=settings.fall_aspect_ratio_threshold,
        angle_threshold_deg=settings.fall_angle_threshold_deg,
        min_visibility=settings.pose_min_visibility,
    )

    bed_occupied, bed_overlap_ratio = detect_bed_occupancy(
        person_boxes,
        pose_landmarks,
        image_shape,
        bed_roi_rel=_bed_roi_rel(),
        overlap_threshold=settings.bed_occupancy_overlap_threshold,
    )

    medicine_taken, hand_mouth_distance = detect_medicine_intake(
        multi_hand_landmarks,
        face_landmarks,
        image_shape,
        threshold=settings.medicine_hand_mouth_threshold,
    )

    waiting_patients = count_waiting_patients(
        person_boxes,
        image_shape,
        bed_roi_rel=_bed_roi_rel(),
        consultation_zone_rel=_consultation_zone_rel(),
    )

    doctor_present, doctor_white_ratio = detect_doctor_presence(
        image,
        person_boxes,
        white_ratio_threshold=settings.doctor_white_color_threshold,
        hsv_lower_s=settings.doctor_hsv_lower_s,
        hsv_upper_s=settings.doctor_hsv_upper_s,
        hsv_lower_v=settings.doctor_hsv_lower_v,
        hsv_upper_v=settings.doctor_hsv_upper_v,
    )

    emergency = False
    if settings.emergency_on_fall and fall:
        emergency = True
    if settings.emergency_on_unattended_bed and bed_occupied and not doctor_present and fall:
        emergency = True

    return {
        "patient_detected": patient_detected,
        "fall": fall,
        "medicine_taken": medicine_taken,
        "waiting_patients": waiting_patients,
        "doctor_present": doctor_present,
        "emergency": emergency,
        "details": {
            "persons_detected": len(person_boxes),
            "pose_landmarks_found": pose_landmarks is not None,
            "bed_overlap_ratio": bed_overlap_ratio,
            "doctor_white_coat_ratio": doctor_white_ratio,
            "fall_torso_angle_deg": torso_angle_deg,
            "fall_aspect_ratio": fall_aspect_ratio,
            "medicine_hand_mouth_distance": hand_mouth_distance,
        },
    }
