# Camera Module — Changelog / Integration Notes

## New: `camera-module/` (standalone, all files new)

A browser-based "Vision HUD" — no backend, no AI/model logic. Opens the
webcam, captures 1 frame/second, calls the **existing** Vision Agent's
`POST /analyze` directly, overlays detections, displays the six required
statuses, and streams the latest analyzed frame to the Manager dashboard.

Run it with:
```bash
cd camera-module
python serve.py
# open http://localhost:8500
```

See `camera-module/README.md` for full details, the assumed `/analyze`
contract, and troubleshooting.

## Changed: `manager-agent/` (additive only — merge these files over your copy)

Files in `manager-agent-CHANGED/` are drop-in replacements/additions for
the corresponding paths in your existing `manager-agent/` repo:

| File | Change |
|---|---|
| `app/routers/camera.py` | **New.** `POST /camera/frame` (ingest), `GET /camera/latest`, `GET /camera/history`. |
| `app/models.py` | **Added** `CameraDetection`, `CameraFrameIngest`, `CameraFrameRecord`, `CameraFrameMeta` schemas. Nothing existing was removed or altered. |
| `app/state.py` | **Added** `latest_camera_frame` + bounded `camera_frame_history` storage and their get/set methods on `ManagerState`. Nothing existing was removed or altered. |
| `app/config.py` | **Added** `camera_frame_max_bytes` and `camera_frame_history_size` settings. Nothing existing was removed or altered. |
| `app/main.py` | **Added** one import (`camera`) and one `app.include_router(camera.router)` line, plus 3 new lines in the `/api` root endpoint listing. Nothing existing was removed or altered. |
| `.env.example` | **Added** `CAMERA_FRAME_MAX_BYTES` / `CAMERA_FRAME_HISTORY_SIZE` documentation block. Nothing existing was removed or altered. |
| `app/static/index.html` | **Added** a "Camera" nav item + a new `<section id="camera-section">` (live frame viewport, HUD status chips, recent-detections table). Existing sections untouched. |
| `app/static/style.css` | **Added** a new `/* Camera page */` block at the end of the file (HUD chips, reticle corners, emergency flash). No existing rule was changed. |
| `app/static/script.js` | **Added** `camera` to `sectionTitles`, plus `renderCameraFrame`, `renderCameraHistory`, `loadCamera`, and a dedicated faster poll interval for the Camera page. Existing functions untouched. |

**Not changed:** the Vision Agent (not part of this repo — untouched by
design), `app/orchestrator.py`, `app/clients.py`, `app/routers/agents.py`,
`app/routers/dashboard.py`, `app/routers/health.py`, `app/routers/logs.py`,
`app/routers/tasks.py`, `app/routers/orchestration.py`, `Dockerfile`,
`docker-compose.yml`, `README.md`, `requirements.txt`.

## Why any backend change was needed at all

The brief said "no backend changes unless required." The Manager Agent
had no existing mechanism to receive or serve a pushed image — the
dashboard's new Camera page has nothing to poll without it. Adding
`POST /camera/frame` + `GET /camera/latest` (+ a small bounded history)
is the minimal surface needed for "stream the latest analyzed frame to
the Manager dashboard." Everything else — the actual computer vision —
still happens entirely inside the existing, untouched Vision Agent.

## Verified

- `manager-agent` (with these changes) boots cleanly, all existing routes
  still respond, and the new `/camera/frame` → `/camera/latest` →
  `/camera/history` round-trip was tested end-to-end.
- `camera-module` static files serve correctly via `serve.py`; both
  `script.js` and `config.js` pass a Node syntax check; HTML tags balance.
- Full webcam capture → live Vision Agent `/analyze` call can't be
  exercised in this sandboxed environment (no webcam, no running Vision
  Agent), so please smoke-test that specific path against your real
  Vision Agent once merged.
