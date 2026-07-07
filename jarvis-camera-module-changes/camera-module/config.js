/**
 * JARVIS Health AI — Camera Module configuration.
 *
 * These are just defaults. The in-app Settings drawer lets you change any
 * of these at runtime; changes are persisted to localStorage (this is a
 * standalone local web app running in your own browser, not a hosted
 * Claude artifact, so localStorage is fine here).
 *
 * IMPORTANT — Vision API contract assumption:
 * This module calls the EXISTING Vision Agent directly at
 * `${VISION_API_URL}` with `POST /analyze`, sending the captured frame as
 * multipart/form-data (field name configurable, default "frame"). It does
 * NOT go through the Manager Agent's generic `/execute` orchestration path
 * used elsewhere in this project — `/analyze` is treated as the Vision
 * Agent's own dedicated, low-latency endpoint for real-time frame analysis.
 *
 * Expected (assumed) JSON response shape from POST /analyze:
 * {
 *   "patient_detected": true,
 *   "fall_detected": false,
 *   "medicine_taken": false,
 *   "doctor_present": true,
 *   "queue_count": 3,
 *   "emergency": false,
 *   "detections": [
 *     { "label": "patient", "confidence": 0.94, "bbox": [x, y, w, h] }
 *   ]
 * }
 *
 * The response parser (see `normalizeAnalysis` in script.js) is deliberately
 * tolerant of common naming variants (camelCase, nested under "result"/
 * "data", alternate bbox formats) in case your actual Vision Agent's schema
 * differs slightly — adjust `normalizeAnalysis` if needed, no other file
 * should require changes.
 */
const DEFAULT_CONFIG = {
  // Vision Agent base URL + analyze path. Defaults match the Manager
  // Agent's default `VISION_AGENT_URL=http://localhost:8001` from
  // manager-agent/.env.example, with the dedicated /analyze path.
  visionApiUrl: "http://localhost:8001/analyze",
  visionHealthUrl: "http://localhost:8001/health",

  // Manager Agent base URL (for streaming the latest analyzed frame to
  // its dashboard's Camera page). Matches manager-agent's default port.
  managerBaseUrl: "http://localhost:8000",

  // Capture cadence in milliseconds (spec: one frame per second).
  captureIntervalMs: 1000,

  // Multipart form field name the Vision Agent expects for the image.
  frameFieldName: "frame",

  // JPEG quality (0-1) and max width used when compressing captured frames.
  jpegQuality: 0.75,
  maxFrameWidth: 800,

  // Whether to push each analyzed frame to the Manager dashboard.
  streamToManager: true,
};

const CONFIG_STORAGE_KEY = "jarvis-camera-module-config";

function loadConfig() {
  try {
    const saved = JSON.parse(localStorage.getItem(CONFIG_STORAGE_KEY) || "{}");
    return { ...DEFAULT_CONFIG, ...saved };
  } catch {
    return { ...DEFAULT_CONFIG };
  }
}

function saveConfig(config) {
  localStorage.setItem(CONFIG_STORAGE_KEY, JSON.stringify(config));
}
