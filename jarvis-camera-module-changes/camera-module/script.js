/* =========================================================================
   JARVIS Health AI — Camera Module
   Opens the laptop webcam, captures one frame per second, sends it to the
   EXISTING Vision Agent's `POST /analyze` endpoint, overlays the returned
   detections on the live feed, displays the six required status readouts,
   and streams the latest analyzed frame to the Manager Agent's dashboard.

   This file contains NO model/AI logic of its own — only capture, a
   tolerant response parser (field-name normalization), and rendering.
   ========================================================================= */

let config = loadConfig();

// ---------------------------------------------------------------------
// Element refs
// ---------------------------------------------------------------------
const videoEl = document.getElementById("videoEl");
const videoFrame = document.getElementById("videoFrame");
const overlayCanvas = document.getElementById("overlayCanvas");
const overlayCtx = overlayCanvas.getContext("2d");
const captureCanvas = document.getElementById("captureCanvas");

const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const frameCountEl = document.getElementById("frameCount");
const captureIndicator = document.getElementById("captureIndicator");

const readoutClock = document.getElementById("readoutClock");
const readoutLatency = document.getElementById("readoutLatency");
const readoutInterval = document.getElementById("readoutInterval");

const emergencyOverlay = document.getElementById("emergencyOverlay");
const activityLog = document.getElementById("activityLog");

const pillVision = document.getElementById("pillVision");
const pillManager = document.getElementById("pillManager");

const settingsBtn = document.getElementById("settingsBtn");
const closeDrawerBtn = document.getElementById("closeDrawerBtn");
const settingsDrawer = document.getElementById("settingsDrawer");
const drawerBackdrop = document.getElementById("drawerBackdrop");
const saveCfgBtn = document.getElementById("saveCfgBtn");
const testVisionBtn = document.getElementById("testVisionBtn");
const testManagerBtn = document.getElementById("testManagerBtn");
const drawerTestOut = document.getElementById("drawerTestOut");

// ---------------------------------------------------------------------
// Runtime state
// ---------------------------------------------------------------------
let mediaStream = null;
let captureTimer = null;
let frameCount = 0;
let lastSentFrameSize = { width: 0, height: 0 };
let lastEmergencyState = false;
let audioCtx = null;

// ---------------------------------------------------------------------
// Clock
// ---------------------------------------------------------------------
setInterval(() => {
  readoutClock.textContent = new Date().toLocaleTimeString([], { hour12: false });
}, 1000);
readoutInterval.textContent = `${config.captureIntervalMs} ms cycle`;

// ---------------------------------------------------------------------
// Settings drawer
// ---------------------------------------------------------------------
function populateSettingsForm() {
  document.getElementById("cfgVisionUrl").value = config.visionApiUrl;
  document.getElementById("cfgVisionHealthUrl").value = config.visionHealthUrl;
  document.getElementById("cfgManagerUrl").value = config.managerBaseUrl;
  document.getElementById("cfgInterval").value = config.captureIntervalMs;
  document.getElementById("cfgFieldName").value = config.frameFieldName;
  document.getElementById("cfgQuality").value = config.jpegQuality;
  document.getElementById("cfgStream").checked = config.streamToManager;
}

function openDrawer() {
  populateSettingsForm();
  settingsDrawer.classList.add("open");
  drawerBackdrop.classList.add("open");
}
function closeDrawer() {
  settingsDrawer.classList.remove("open");
  drawerBackdrop.classList.remove("open");
}

settingsBtn.addEventListener("click", openDrawer);
closeDrawerBtn.addEventListener("click", closeDrawer);
drawerBackdrop.addEventListener("click", closeDrawer);

saveCfgBtn.addEventListener("click", () => {
  config = {
    ...config,
    visionApiUrl: document.getElementById("cfgVisionUrl").value.trim(),
    visionHealthUrl: document.getElementById("cfgVisionHealthUrl").value.trim(),
    managerBaseUrl: document.getElementById("cfgManagerUrl").value.trim().replace(/\/$/, ""),
    captureIntervalMs: parseInt(document.getElementById("cfgInterval").value, 10) || 1000,
    frameFieldName: document.getElementById("cfgFieldName").value.trim() || "frame",
    jpegQuality: parseFloat(document.getElementById("cfgQuality").value) || 0.75,
    streamToManager: document.getElementById("cfgStream").checked,
  };
  saveConfig(config);
  readoutInterval.textContent = `${config.captureIntervalMs} ms cycle`;
  drawerTestOut.textContent = "Saved. Changes apply on the next capture cycle.";

  // Restart the capture loop with the new interval if currently running.
  if (captureTimer) {
    clearInterval(captureTimer);
    captureTimer = setInterval(analyzeCycle, config.captureIntervalMs);
  }
});

testVisionBtn.addEventListener("click", async () => {
  drawerTestOut.textContent = "Pinging Vision API health endpoint…";
  try {
    const res = await fetch(document.getElementById("cfgVisionHealthUrl").value.trim(), { method: "GET" });
    drawerTestOut.textContent = `Vision Agent responded: HTTP ${res.status}`;
    setPill(pillVision, res.ok);
  } catch (err) {
    drawerTestOut.textContent = `Vision Agent unreachable: ${err.message}`;
    setPill(pillVision, false);
  }
});

testManagerBtn.addEventListener("click", async () => {
  drawerTestOut.textContent = "Pinging Manager Agent /health…";
  try {
    const base = document.getElementById("cfgManagerUrl").value.trim().replace(/\/$/, "");
    const res = await fetch(`${base}/health`, { method: "GET" });
    const body = await res.json().catch(() => ({}));
    drawerTestOut.textContent = `Manager responded: HTTP ${res.status}\n${JSON.stringify(body, null, 2)}`;
    setPill(pillManager, res.ok);
  } catch (err) {
    drawerTestOut.textContent = `Manager unreachable: ${err.message}`;
    setPill(pillManager, false);
  }
});

function setPill(el, online, detail) {
  el.classList.toggle("online", !!online);
  el.classList.toggle("error", online === false);
  if (detail) el.title = detail;
}

// ---------------------------------------------------------------------
// Camera lifecycle
// ---------------------------------------------------------------------
async function startCamera() {
  try {
    unlockAudio();
    mediaStream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
    videoEl.srcObject = mediaStream;

    await new Promise((resolve) => {
      videoEl.onloadedmetadata = () => resolve();
    });

    overlayCanvas.width = videoEl.videoWidth;
    overlayCanvas.height = videoEl.videoHeight;

    videoFrame.classList.add("is-live");
    startBtn.disabled = true;
    stopBtn.disabled = false;
    captureIndicator.classList.add("live");
    captureIndicator.innerHTML = `<i class="capture-dot"></i>LIVE`;

    captureTimer = setInterval(analyzeCycle, config.captureIntervalMs);
    analyzeCycle(); // run one immediately instead of waiting a full interval
  } catch (err) {
    console.error("Failed to start camera:", err);
    alert(`Could not access the webcam: ${err.message}\n\nMake sure this page is served over http://localhost or https:// (not file://) and camera permission is granted.`);
  }
}

function stopCamera() {
  if (captureTimer) clearInterval(captureTimer);
  captureTimer = null;
  if (mediaStream) {
    mediaStream.getTracks().forEach((t) => t.stop());
    mediaStream = null;
  }
  videoEl.srcObject = null;
  videoFrame.classList.remove("is-live");
  startBtn.disabled = false;
  stopBtn.disabled = true;
  captureIndicator.classList.remove("live");
  captureIndicator.innerHTML = `<i class="capture-dot"></i>STANDBY`;
  overlayCtx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
  setEmergency(false);
}

startBtn.addEventListener("click", startCamera);
stopBtn.addEventListener("click", stopCamera);

// ---------------------------------------------------------------------
// Frame capture (downscaled JPEG for upload)
// ---------------------------------------------------------------------
function captureFrameBlob() {
  return new Promise((resolve, reject) => {
    const vw = videoEl.videoWidth;
    const vh = videoEl.videoHeight;
    if (!vw || !vh) return reject(new Error("Video not ready"));

    const scale = Math.min(1, config.maxFrameWidth / vw);
    const w = Math.round(vw * scale);
    const h = Math.round(vh * scale);

    captureCanvas.width = w;
    captureCanvas.height = h;
    const ctx = captureCanvas.getContext("2d");
    ctx.drawImage(videoEl, 0, 0, w, h);

    lastSentFrameSize = { width: w, height: h };

    captureCanvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error("toBlob failed"))),
      "image/jpeg",
      config.jpegQuality
    );
  });
}

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => resolve(reader.result.split(",")[1]);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

// ---------------------------------------------------------------------
// Vision API analysis cycle — the core 1-frame-per-second loop
// ---------------------------------------------------------------------
async function analyzeCycle() {
  if (!mediaStream) return;

  let blob;
  try {
    blob = await captureFrameBlob();
  } catch (err) {
    console.warn("Frame capture skipped:", err.message);
    return;
  }

  const form = new FormData();
  form.append(config.frameFieldName, blob, "frame.jpg");

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);
  const t0 = performance.now();

  try {
    const res = await fetch(config.visionApiUrl, {
      method: "POST",
      body: form,
      signal: controller.signal,
    });
    clearTimeout(timeout);
    const latencyMs = performance.now() - t0;

    if (!res.ok) throw new Error(`Vision API responded with HTTP ${res.status}`);

    const raw = await res.json();
    const data = normalizeAnalysis(raw);

    setPill(pillVision, true);
    readoutLatency.textContent = `${Math.round(latencyMs)} ms`;
    frameCount += 1;
    frameCountEl.textContent = frameCount;

    updateHUD(data);
    drawOverlay(data.detections);
    logActivity(data);

    if (config.streamToManager) {
      pushToManager(blob, data).catch((err) => {
        console.warn("Manager streaming failed:", err.message);
        setPill(pillManager, false, err.message);
      });
    }
  } catch (err) {
    clearTimeout(timeout);
    console.error("Vision API analysis failed:", err);
    setPill(pillVision, false, err.message);
    readoutLatency.textContent = "timeout/err";
  }
}

// ---------------------------------------------------------------------
// Tolerant response parsing — adapt here if your Vision Agent's actual
// /analyze response uses different field names than assumed in config.js.
// ---------------------------------------------------------------------
function normalizeAnalysis(raw) {
  const body = raw?.result || raw?.data || raw || {};

  const pick = (obj, keys, fallback) => {
    for (const k of keys) {
      if (obj[k] !== undefined && obj[k] !== null) return obj[k];
    }
    return fallback;
  };

  const detectionsRaw = pick(body, ["detections", "objects", "boxes", "predictions"], []);
  const detections = Array.isArray(detectionsRaw) ? detectionsRaw.map(normalizeDetection) : [];

  return {
    patient_detected: !!pick(body, ["patient_detected", "patientDetected", "patient"], false),
    fall_detected: !!pick(body, ["fall_detected", "fallDetected", "fall"], false),
    medicine_taken: !!pick(body, ["medicine_taken", "medicineTaken", "medicine"], false),
    doctor_present: !!pick(body, ["doctor_present", "doctorPresent", "doctor"], false),
    queue_count: Number(pick(body, ["queue_count", "queueCount", "queue"], 0)) || 0,
    emergency: !!pick(body, ["emergency", "is_emergency", "alert"], false),
    detections,
  };
}

function normalizeDetection(d) {
  const label = d.label || d.class || d.name || "object";
  const confidence = d.confidence ?? d.score ?? null;

  let bbox = d.bbox || d.box || null;
  if (!bbox && d.xyxy) {
    const [x1, y1, x2, y2] = d.xyxy;
    bbox = [x1, y1, x2 - x1, y2 - y1];
  }
  if (!bbox && d.x !== undefined && d.width !== undefined) {
    bbox = [d.x, d.y, d.width, d.height];
  }
  return { label, confidence, bbox };
}

// ---------------------------------------------------------------------
// HUD status chip rendering
// ---------------------------------------------------------------------
function setChip(id, active) {
  document.getElementById(id).classList.toggle("is-active", !!active);
}

function updateHUD(data) {
  setChip("chipPatient", data.patient_detected);
  setChip("chipFall", data.fall_detected);
  setChip("chipMedicine", data.medicine_taken);
  setChip("chipDoctor", data.doctor_present);
  document.getElementById("chipQueueValue").textContent = data.queue_count;
  setChip("chipQueue", data.queue_count > 0);
  setChip("chipEmergency", data.emergency);

  setEmergency(data.emergency);
}

function setEmergency(active) {
  emergencyOverlay.classList.toggle("active", !!active);
  if (active && !lastEmergencyState) {
    playEmergencyBeep();
  }
  lastEmergencyState = !!active;
}

// ---------------------------------------------------------------------
// Overlay: draw detection boxes onto the canvas layered over the video
// ---------------------------------------------------------------------
function drawOverlay(detections) {
  overlayCtx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
  if (!detections || !detections.length) return;

  const cw = overlayCanvas.width;
  const ch = overlayCanvas.height;
  const sw = lastSentFrameSize.width || cw;
  const sh = lastSentFrameSize.height || ch;

  detections.forEach((det) => {
    if (!det.bbox || det.bbox.length !== 4) return;
    let [x, y, w, h] = det.bbox;

    // Heuristic: values <= 1.5 are treated as fractions of the frame;
    // larger values are treated as pixel coordinates in the *sent* frame
    // (which we then scale up to the overlay canvas's native resolution).
    const isFraction = Math.max(x, y, w, h) <= 1.5;
    if (isFraction) {
      x *= cw; y *= ch; w *= cw; h *= ch;
    } else {
      const scaleX = cw / sw;
      const scaleY = ch / sh;
      x *= scaleX; w *= scaleX;
      y *= scaleY; h *= scaleY;
    }

    const isAlert = /fall|emergency/i.test(det.label);
    const color = isAlert ? "#ff3b3b" : "#4fd8ff";

    overlayCtx.strokeStyle = color;
    overlayCtx.lineWidth = 2.5;
    overlayCtx.shadowColor = color;
    overlayCtx.shadowBlur = 6;
    overlayCtx.strokeRect(x, y, w, h);

    const label = det.confidence != null
      ? `${det.label} ${(det.confidence * 100).toFixed(0)}%`
      : det.label;

    overlayCtx.font = "600 13px 'IBM Plex Mono', monospace";
    const textWidth = overlayCtx.measureText(label).width;
    overlayCtx.shadowBlur = 0;
    overlayCtx.fillStyle = "rgba(0, 8, 16, 0.75)";
    overlayCtx.fillRect(x, Math.max(0, y - 20), textWidth + 12, 20);
    overlayCtx.fillStyle = color;
    overlayCtx.fillText(label, x + 6, Math.max(14, y - 6));
  });
}

// ---------------------------------------------------------------------
// Activity log
// ---------------------------------------------------------------------
function logActivity(data) {
  if (activityLog.querySelector(".activity-empty")) activityLog.innerHTML = "";

  const time = new Date().toLocaleTimeString([], { hour12: false });
  const flags = [];
  if (data.patient_detected) flags.push("patient");
  if (data.fall_detected) flags.push("FALL");
  if (data.medicine_taken) flags.push("medicine");
  if (data.doctor_present) flags.push("doctor");
  if (data.queue_count) flags.push(`queue:${data.queue_count}`);
  if (data.emergency) flags.push("EMERGENCY");

  const row = document.createElement("div");
  row.className = "activity-row" + (data.emergency ? " emergency" : data.fall_detected ? " fall" : "");
  row.textContent = `${time}  ${flags.length ? flags.join(" · ") : "no detections"}`;
  activityLog.prepend(row);

  while (activityLog.children.length > 30) {
    activityLog.removeChild(activityLog.lastChild);
  }
}

// ---------------------------------------------------------------------
// Stream latest analyzed frame to the Manager dashboard
// ---------------------------------------------------------------------
async function pushToManager(blob, data) {
  const base64 = await blobToBase64(blob);
  const payload = {
    frame_base64: base64,
    patient_detected: data.patient_detected,
    fall_detected: data.fall_detected,
    medicine_taken: data.medicine_taken,
    doctor_present: data.doctor_present,
    queue_count: data.queue_count,
    emergency: data.emergency,
    detections: data.detections.map((d) => ({
      label: d.label,
      confidence: d.confidence,
      bbox: d.bbox,
    })),
    source: "camera-module",
    captured_at: new Date().toISOString(),
  };

  const res = await fetch(`${config.managerBaseUrl}/camera/frame`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) throw new Error(`Manager responded with HTTP ${res.status}`);
  setPill(pillManager, true);
}

// ---------------------------------------------------------------------
// Emergency audio cue (created lazily on a user gesture to satisfy
// browser autoplay policies)
// ---------------------------------------------------------------------
function unlockAudio() {
  if (!audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  }
}

function playEmergencyBeep() {
  if (!audioCtx) return;
  const now = audioCtx.currentTime;
  [0, 0.22, 0.44].forEach((offset) => {
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "square";
    osc.frequency.value = 880;
    gain.gain.setValueAtTime(0.08, now + offset);
    gain.gain.exponentialRampToValueAtTime(0.001, now + offset + 0.18);
    osc.connect(gain).connect(audioCtx.destination);
    osc.start(now + offset);
    osc.stop(now + offset + 0.2);
  });
}

// ---------------------------------------------------------------------
// Initial health pings (best-effort, non-blocking)
// ---------------------------------------------------------------------
(async function initialHealthCheck() {
  try {
    const res = await fetch(config.visionHealthUrl);
    setPill(pillVision, res.ok);
  } catch {
    setPill(pillVision, false);
  }
  try {
    const res = await fetch(`${config.managerBaseUrl}/health`);
    setPill(pillManager, res.ok);
  } catch {
    setPill(pillManager, false);
  }
})();
