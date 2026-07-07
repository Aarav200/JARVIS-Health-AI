"""
Basic integration tests for the Vision Agent API.

These tests use synthetically generated frames (no real camera or dataset
required) so they run anywhere, including CI. They check the *shape* and
*type correctness* of the response rather than asserting exact detection
outcomes on plain synthetic imagery.
"""

import io

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _encode_frame(image: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".jpg", image)
    assert ok
    return buf.tobytes()


def _blank_frame(w=640, h=480, color=(30, 30, 30)) -> np.ndarray:
    frame = np.zeros((h, w, 3), dtype=np.uint8)
    frame[:] = color
    return frame


def test_root():
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["service"] == "vision-agent"
    assert "fall_detection" in body["capabilities"]


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_analyze_empty_room_returns_valid_schema():
    frame = _blank_frame()
    jpg_bytes = _encode_frame(frame)

    resp = client.post(
        "/analyze",
        files={"frame": ("frame.jpg", io.BytesIO(jpg_bytes), "image/jpeg")},
    )

    assert resp.status_code == 200
    body = resp.json()

    for key in (
        "patient_detected",
        "fall",
        "medicine_taken",
        "waiting_patients",
        "doctor_present",
        "emergency",
        "timestamp",
        "details",
    ):
        assert key in body

    assert isinstance(body["patient_detected"], bool)
    assert isinstance(body["fall"], bool)
    assert isinstance(body["medicine_taken"], bool)
    assert isinstance(body["waiting_patients"], int)
    assert isinstance(body["doctor_present"], bool)
    assert isinstance(body["emergency"], bool)

    # A flat, empty-colour frame should not contain any detected person.
    assert body["patient_detected"] is False
    assert body["waiting_patients"] == 0
    assert body["fall"] is False


def test_analyze_rejects_empty_file():
    resp = client.post(
        "/analyze",
        files={"frame": ("empty.jpg", io.BytesIO(b""), "image/jpeg")},
    )
    assert resp.status_code == 400


def test_analyze_rejects_corrupt_image():
    resp = client.post(
        "/analyze",
        files={"frame": ("bad.jpg", io.BytesIO(b"not an image"), "image/jpeg")},
    )
    assert resp.status_code == 422


def test_analyze_requires_file_field():
    resp = client.post("/analyze")
    assert resp.status_code == 422
