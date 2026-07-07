# JARVIS Health AI — Camera Module

A standalone, client-side "Vision HUD" that opens the laptop webcam,
captures one frame per second, sends it to the **existing Vision Agent's
`POST /analyze` endpoint**, overlays the returned detections on the live
feed, and streams the latest analyzed frame to the Manager Agent's
dashboard (new **Camera** page).

**This module contains no AI/model logic of its own.** It is capture →
call the existing Vision API → render the response. It does not modify
the Vision Agent or any other agent.

---

## What this does NOT do

- It does **not** implement any detection/inference — that's the Vision
  Agent's job, called through its existing `/analyze` endpoint.
- It does **not** modify the Vision Agent, Manager Agent's orchestration
  logic, or any other agent.
- It does **not** route through the Manager's generic `/vision` →
  `/execute` orchestration path (that path is JSON-envelope based and
  isn't suited to a 1-frame-per-second image upload loop). It calls the
  Vision Agent directly, the same way you'd call any REST API.

## Architecture

```
┌────────────────────┐        POST /analyze (multipart JPEG)      ┌───────────────┐
│   Camera Module      │ ─────────────────────────────────────▶ │  Vision Agent   │
│  (this folder,       │ ◀───────────────────────────────────── │  (unchanged,    │
│   runs in browser)    │        JSON detections                  │   existing)     │
└──────────┬──────────┘                                          └───────────────┘
           │  POST /camera/frame (latest analyzed frame + detections)
           ▼
┌────────────────────┐
│   Manager Agent      │  →  dashboard "Camera" page (GET /camera/latest)
│  (small additive      │
│   endpoint added)     │
└────────────────────┘
```

## Assumed Vision API contract

Since the Vision Agent's source wasn't part of what was shared, this
module assumes the following about its **existing** `POST /analyze`
endpoint (adjust `config.js` / `normalizeAnalysis()` in `script.js` if
your actual contract differs — no other file needs to change):

- **Request:** `multipart/form-data` with one file field (default name
  `frame`, configurable in Settings) containing a JPEG image.
- **Response:** JSON containing (any common naming variant is tolerated —
  see `normalizeAnalysis()`):

```json
{
  "patient_detected": true,
  "fall_detected": false,
  "medicine_taken": false,
  "doctor_present": true,
  "queue_count": 3,
  "emergency": false,
  "detections": [
    { "label": "patient", "confidence": 0.94, "bbox": [0.12, 0.30, 0.25, 0.40] }
  ]
}
```

`bbox` is accepted either as `[x, y, w, h]` fractions of the frame
(0–1, recommended) or pixel coordinates relative to the uploaded frame.

- **Health check:** `GET /health` (matches the convention already used
  by all four agents per the Manager Agent's own README).

## Setup

1. Make sure your Vision Agent is running and reachable (default assumed
   at `http://localhost:8001`, matching the Manager's own default
   `VISION_AGENT_URL`).
2. Make sure the Manager Agent is running (default `http://localhost:8000`)
   if you want frames to stream to its dashboard.
3. Serve this folder over `http://localhost` (webcam access requires a
   secure context — `file://` will not work in most browsers):

```bash
cd camera-module
python serve.py            # defaults to http://localhost:8500
```

4. Open **http://localhost:8500/** in your browser.
5. Click the ⚙ icon (top right) to confirm/adjust:
   - Vision API endpoint (`POST /analyze`)
   - Vision API health endpoint (`GET /health`)
   - Manager Agent base URL
   - Capture interval (default 1000 ms = 1 frame/second)
   - Frame form field name
   - Whether to stream to the Manager dashboard
6. Click **Engage Camera** and grant webcam permission.

## Features

| Feature | Where |
|---|---|
| Opens laptop webcam | `startCamera()` in `script.js` |
| Captures one frame/second | `setInterval(analyzeCycle, config.captureIntervalMs)` (default 1000ms) |
| Sends frame to `POST /analyze` | `analyzeCycle()` — multipart/form-data upload |
| Receives JSON, overlays detections | `normalizeAnalysis()` + `drawOverlay()` |
| Patient Detected / Fall / Medicine Taken / Doctor Present / Queue Count / Emergency | HUD chips in the status rail, updated by `updateHUD()` |
| Streams latest analyzed frame to Manager dashboard | `pushToManager()` → `POST {manager}/camera/frame` |
| Dark futuristic / glassmorphism / Iron Man HUD | `style.css` — glass panels, reticle corners, targeting rings, scan sweep, emergency vignette |

## Manager Agent changes (minimal, additive only)

To support "stream the latest analyzed frame to the Manager dashboard",
a small additive-only set of changes was made to the Manager Agent (see
the project's top-level CHANGELOG for the exact file list):

- `POST /camera/frame` — receive the latest analyzed frame + detections
- `GET /camera/latest` — serve it to the dashboard's new Camera page
- `GET /camera/history` — bounded recent-detections feed (no image bytes)
- A new **Camera** tab on the existing dashboard UI

No existing Manager routes, orchestration logic, or the Vision Agent
itself were modified.

## Troubleshooting

- **"Could not access the webcam"** — make sure you're on
  `http://localhost:...` (not `file://`) and that you clicked "Allow"
  on the browser's camera permission prompt.
- **Vision pill stays red** — check the Vision API URL in Settings, and
  that the Vision Agent is actually running and CORS-enabled for
  browser requests (add appropriate CORS headers on the Vision Agent
  if calling cross-origin).
- **Manager pill stays red** — check the Manager base URL in Settings
  and that the Manager Agent is running with CORS enabled (it is, by
  default, in `manager-agent/app/main.py`).
