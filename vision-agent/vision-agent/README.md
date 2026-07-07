# Vision Agent

A standalone computer-vision microservice for hospital camera monitoring.
Given a single camera frame, it returns a combined **Health Status JSON**
covering patient presence, falls, bed occupancy, medicine intake, waiting
queue size and doctor presence.

This service is self-contained: it does **not** include a Manager, Dashboard,
Analytics, or Communication layer. It is purely the vision/detection layer,
designed to be called over REST by whatever orchestration layer sits above it.

---

## Tech Stack

| Component        | Technology                                   |
|-------------------|-----------------------------------------------|
| Language          | Python 3.10+                                  |
| API framework     | FastAPI + Uvicorn                             |
| Computer vision   | OpenCV (HOG person detector, colour analysis) |
| Pose/hand/face ML | MediaPipe (Pose, Hands, Face Mesh)            |

No external model downloads are required — OpenCV's built-in HOG+SVM
pedestrian detector and MediaPipe's bundled models are used, so the
service works fully offline after `pip install`.

---

## Capabilities

| Capability                    | How it works                                                                                                   |
|--------------------------------|------------------------------------------------------------------------------------------------------------------|
| **Patient Detection**          | HOG pedestrian detection OR a resolved MediaPipe Pose skeleton (catches lying-down patients HOG alone misses). |
| **Fall Detection**             | MediaPipe Pose: torso-angle-from-vertical + body bounding-box aspect ratio. Horizontal body ⇒ fall.             |
| **Bed Occupancy Detection**    | Overlap ratio between detected person(s) and a configurable Bed ROI (region of interest) in the frame.          |
| **Medicine Intake Detection**  | MediaPipe Hands + Face Mesh: detects a hand-to-mouth gesture (fingertip cluster close to the mouth landmark).   |
| **Queue Counting**             | Counts HOG-detected persons who fall outside the Bed ROI and the Consultation Zone.                             |
| **Doctor Presence Detection**  | HSV colour analysis of each detected person's torso crop, looking for a white/light lab-coat colour signature.  |

All thresholds and zones are configurable via environment variables — see
`.env.example`.

---

## Project Structure

```
vision-agent/
├── app/
│   ├── main.py                  # FastAPI app, routes
│   ├── pipeline.py              # Orchestrates all detectors per frame
│   ├── config.py                # Environment-driven settings
│   ├── schemas.py                # Pydantic request/response models
│   └── detectors/
│       ├── utils.py             # HOG person detection + geometry helpers
│       ├── patient_detection.py
│       ├── fall_detection.py
│       ├── bed_occupancy.py
│       ├── medicine_intake.py
│       ├── queue_counting.py
│       └── doctor_presence.py
├── tests/
│   └── test_api.py              # API integration tests (synthetic frames)
├── requirements.txt
├── .env.example
├── Dockerfile
├── run.py
└── README.md
```

---

## Setup

### 1. Clone / unzip and enter the project

```bash
cd vision-agent
```

### 2. Create a virtual environment (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
cp .env.example .env
# Edit .env: set BED_ROI_*, CONSULTATION_ZONE_*, thresholds, etc.
# to match your camera's field of view.
```

### 5. Run the service

```bash
python run.py
```

Or directly with uvicorn (useful for `--reload` during development):

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The service will be available at `http://localhost:8000`.
Interactive API docs (Swagger UI) are auto-generated at
`http://localhost:8000/docs`.

### 6. Run with Docker (optional)

```bash
docker build -t vision-agent .
docker run -p 8000:8000 --env-file .env vision-agent
```

---

## API Reference

### `POST /analyze`

Analyzes a single camera frame and returns the Health Status JSON.

**Request:** `multipart/form-data`

| Field   | Type | Description                                   |
|---------|------|------------------------------------------------|
| `frame` | file | Camera frame image (`jpg`, `png`, `bmp`, `webp`) |

Optional header (only enforced if `VISION_AGENT_API_KEY` is set in `.env`):

```
X-API-Key: <your key>
```

**Example (curl):**

```bash
curl -X POST "http://localhost:8000/analyze" \
  -H "accept: application/json" \
  -F "frame=@/path/to/camera_frame.jpg"
```

**Example (Python):**

```python
import requests

with open("camera_frame.jpg", "rb") as f:
    resp = requests.post(
        "http://localhost:8000/analyze",
        files={"frame": f},
    )

print(resp.json())
```

**Response `200 OK`:**

```json
{
  "patient_detected": true,
  "fall": false,
  "medicine_taken": true,
  "waiting_patients": 15,
  "doctor_present": true,
  "emergency": false,
  "timestamp": "2026-07-06T10:15:32.123456+00:00",
  "details": {
    "persons_detected": 16,
    "pose_landmarks_found": true,
    "bed_overlap_ratio": 0.62,
    "doctor_white_coat_ratio": 0.41,
    "fall_torso_angle_deg": 12.4,
    "fall_aspect_ratio": 0.58,
    "medicine_hand_mouth_distance": 0.31
  }
}
```

The top-level fields (`patient_detected`, `fall`, `medicine_taken`,
`waiting_patients`, `doctor_present`, `emergency`) match the required
output contract exactly. `timestamp` and `details` are additive fields
provided for observability/tuning and can be safely ignored by consumers
that only care about the core contract.

**Error responses:**

| Status | Reason                                  |
|--------|------------------------------------------|
| 400    | Empty file, or file exceeds `MAX_UPLOAD_MB` |
| 401    | Invalid/missing `X-API-Key` (if enabled)  |
| 422    | File could not be decoded as an image     |
| 500    | Unexpected internal error during analysis |

### `GET /health`

Liveness/readiness probe for the service process (not the patient's
health). Returns `{"status": "ok", "timestamp": "..."}`.

### `GET /`

Returns service metadata and the list of enabled capabilities.

---

## Tuning for Your Camera

All spatial parameters (Bed ROI, Consultation Zone) are expressed as
**fractions of the frame (0.0–1.0)**, not pixels, so they remain valid
regardless of camera resolution. To tune for a new camera:

1. Capture a representative frame from the camera.
2. Note the fractional bounding box of the bed and the consultation area
   (e.g. bed occupies the middle 45% of width, starting at 30% from the left).
3. Set `BED_ROI_X/Y/W/H` and `CONSULTATION_ZONE_X/Y/W/H` in `.env` accordingly.
4. Adjust detection thresholds (`FALL_ASPECT_RATIO_THRESHOLD`,
   `DOCTOR_WHITE_COLOR_THRESHOLD`, etc.) by testing against sample footage
   from that specific room (lighting and coat colour vary by site).

The `details` object returned by `/analyze` exposes the raw
overlap ratios, angles, and distances used internally — use it to see how
close a frame is to crossing a threshold while tuning.

---

## Design Notes / Limitations

- **Single-frame analysis**: `/analyze` processes one frame per call. Fall
  and medicine-intake detection are inherently more reliable with a short
  temporal window (a few consecutive frames); for production use, a
  calling layer should sample frames every N seconds and optionally smooth
  results over a small sliding window before alerting.
- **Doctor detection** uses a colour heuristic (white/light coat), which is
  fast and requires no extra models but is sensitive to what staff actually
  wear on-site. Swap in a trained classifier behind the same function
  signature (`detect_doctor_presence`) if a uniform colour heuristic isn't
  suitable for your facility.
- **Person detection** uses OpenCV's built-in HOG+SVM pedestrian detector
  so the service has zero external model-download dependencies. It works
  well for upright, mostly-unoccluded people (e.g. a waiting room/corridor
  view) but is less reliable for people lying down — which is why fall and
  bed-occupancy detection primarily rely on MediaPipe Pose instead.
- **Concurrency**: MediaPipe's Python graph objects are created once at
  startup and reused, guarded by a single lock, since MediaPipe is not
  guaranteed safe for concurrent calls from multiple threads. This is
  appropriate for camera-frame arrival rates (seconds between frames); for
  very high-throughput multi-camera deployments, run multiple worker
  processes (e.g. `uvicorn --workers N`) behind a load balancer instead of
  increasing in-process concurrency.

---

## Running Tests

```bash
pytest -v
```

Tests use synthetically generated frames (solid-colour images), so they
run anywhere without needing a camera or dataset, and check response
schema/types rather than exact detection outcomes on non-representative
synthetic imagery.
