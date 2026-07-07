/* =========================================================================
   JARVIS Health AI — Manager Agent Dashboard
   Pulls live data from the Manager Agent's own orchestration endpoints:
     GET /dashboard/summary
     GET /agents
     GET /tasks
     GET /logs
   The "Hospital Ops" tab renders illustrative sample data (clearly labeled)
   since that domain data is produced by the downstream agents, not the
   Manager itself.
   ========================================================================= */

const API_BASE = "";
const $ = (s) => document.querySelector(s);

const reduceMotion =
window.matchMedia("(prefers-reduced-motion: reduce)").matches;
// ---------------------------------------------------------------------
// Navigation
// ---------------------------------------------------------------------

const sectionTitles = {
  overview: "Overview",
  agents: "Agent Status",
  tasks: "Task Queue",
  logs: "Logs",
  hospital: "Hospital Operations",
  vision: "AI Vision",
  voice: "Voice",
  admin: "Admin"
};

document.querySelectorAll(".nav-item").forEach((item) => {
  item.addEventListener("click", () => {
    document.querySelectorAll(".nav-item").forEach((i) => i.classList.remove("active"));
    document.querySelectorAll(".section").forEach((s) => s.classList.remove("active"));
    item.classList.add("active");
    const key = item.dataset.section;
    document.getElementById(`${key}-section`)?.classList.add("active");
    if (key === "overview") document.getElementById("overview").classList.add("active");
    document.getElementById("pageTitle").textContent = sectionTitles[key] || "Overview";
  });
});

document.getElementById("refreshBtn").addEventListener("click", () => loadAll());

// ---------------------------------------------------------------------
// Fetch helpers
// ---------------------------------------------------------------------

async function getJSON(path) {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return res.json();
}

function fmtTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function setConn(online) {
  const dot = document.getElementById("connPulse");
  const label = document.getElementById("connLabel");
  dot.className = `pulse-dot ${online ? "online" : "offline"}`;
  label.textContent = online ? "Manager online" : "Manager unreachable";
}

// ---------------------------------------------------------------------
// Renderers
// ---------------------------------------------------------------------

function renderStats(summary) {
  document.getElementById("statAgentsOnline").textContent =
    `${summary.agents_online}/${summary.total_agents}`;
  document.getElementById("statTasksQueued").textContent = summary.tasks_queued;
  document.getElementById("statTasksCompleted").textContent = summary.tasks_completed;
  document.getElementById("statTasksFailed").textContent = summary.tasks_failed;
}

function stateClass(state) {
  return { online: "state-online", degraded: "state-degraded", offline: "state-offline" }[state]
    || "state-unknown";
}

function renderAgentGrid(agentStatuses) {
  const grid = document.getElementById("agentGrid");
  grid.innerHTML = agentStatuses.map((a) => `
    <div class="agent-mini-card">
      <div class="agent-mini-name">${a.agent}</div>
      <span class="agent-mini-state ${stateClass(a.state)}">● ${a.state}</span>
    </div>
  `).join("");
}

function renderAgentsTable(agentStatuses) {
  const tbody = document.querySelector("#agentsTable tbody");
  if (!agentStatuses.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="table-empty">No agent data yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = agentStatuses.map((a) => `
    <tr>
      <td style="text-transform:capitalize">${a.agent}</td>
      <td>${a.base_url}</td>
      <td><span class="badge ${a.state}">${a.state}</span></td>
      <td>${a.last_latency_ms != null ? a.last_latency_ms + " ms" : "—"}</td>
      <td>${fmtTime(a.last_checked)}</td>
      <td>${a.consecutive_failures}</td>
    </tr>
  `).join("");
}

function renderMiniLogs(logs) {
  const el = document.getElementById("miniLogList");
  renderLogList(el, logs.slice(0, 8));
}

function renderFullLogs(logs) {
  const el = document.getElementById("fullLogList");
  renderLogList(el, logs);
}

function renderLogList(el, logs) {
  if (!logs.length) {
    el.innerHTML = `<div class="log-empty">No logs yet.</div>`;
    return;
  }
  el.innerHTML = logs.map((l) => `
    <div class="log-row">
      <span class="log-level ${l.level}">${l.level}</span>
      <span class="log-message">${l.message}</span>
    </div>
  `).join("");
}

function renderTasksTable(tasks) {
  const tbody = document.querySelector("#tasksTable tbody");
  if (!tasks.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="table-empty">No tasks yet. Submit a request to /vision, /operations, /communication, or /analytics.</td></tr>`;
    return;
  }
  tbody.innerHTML = tasks.map((t) => `
    <tr>
      <td>${t.task_id.slice(0, 8)}…</td>
      <td style="text-transform:capitalize">${t.agent}</td>
      <td><span class="badge ${t.status}">${t.status}</span></td>
      <td>${t.priority}</td>
      <td>${fmtTime(t.created_at)}</td>
      <td>${fmtTime(t.completed_at)}</td>
    </tr>
  `).join("");
}

// ---------------------------------------------------------------------
// Hospital Ops demo widgets (sample data — see panel-note in HTML)
// ---------------------------------------------------------------------

const SAMPLE_HOSPITALS = [
  { name: "St. Xavier General", beds_available: 24, beds_total: 180, occupancy: "87%" },
  { name: "Riverside Medical Center", beds_available: 9, beds_total: 220, occupancy: "96%" },
  { name: "Northgate Community Hospital", beds_available: 41, beds_total: 150, occupancy: "73%" },
];

const SAMPLE_PATIENT_ALERTS = [
  { level: "critical", title: "Room 214 — vitals threshold breached", detail: "HR 142 bpm" },
  { level: "warning", title: "Room 108 — overdue vitals check", detail: "42 min overdue" },
  { level: "info", title: "Room 302 — discharge scheduled", detail: "Today 4:00 PM" },
];

const SAMPLE_MEDICINE_ALERTS = [
  { level: "critical", title: "Insulin (rapid-acting) — low stock", detail: "6 units left" },
  { level: "warning", title: "Amoxicillin 500mg — expiring soon", detail: "Exp. 12 days" },
  { level: "info", title: "Paracetamol IV — restock delivered", detail: "500 units added" },
];

const SAMPLE_ATTENDANCE = [
  { name: "Dr. A. Mehta", dept: "Cardiology", status: "on-duty", shift: "08:00–16:00" },
  { name: "Dr. R. Fernandes", dept: "Emergency", status: "on-duty", shift: "00:00–08:00" },
  { name: "Dr. S. Iyer", dept: "Pediatrics", status: "off-duty", shift: "16:00–00:00" },
  { name: "Dr. K. Nair", dept: "Radiology", status: "on-duty", shift: "08:00–16:00" },
];

function renderHospitalOps() {
  document.getElementById("hospitalGrid").innerHTML = SAMPLE_HOSPITALS.map((h) => `
    <div class="hospital-card">
      <div class="hospital-card-name">${h.name}</div>
      <div class="hospital-metric-row"><span>Beds available</span><span>${h.beds_available}/${h.beds_total}</span></div>
      <div class="hospital-metric-row"><span>Occupancy</span><span>${h.occupancy}</span></div>
    </div>
  `).join("");

  document.getElementById("patientAlerts").innerHTML = SAMPLE_PATIENT_ALERTS.map((a) => `
    <div class="alert-item ${a.level}">
      <span class="dot"></span>
      <span class="alert-title">${a.title}</span>
      <span class="alert-detail">${a.detail}</span>
    </div>
  `).join("");

  document.getElementById("medicineAlerts").innerHTML = SAMPLE_MEDICINE_ALERTS.map((a) => `
    <div class="alert-item ${a.level}">
      <span class="dot"></span>
      <span class="alert-title">${a.title}</span>
      <span class="alert-detail">${a.detail}</span>
    </div>
  `).join("");

  document.querySelector("#attendanceTable tbody").innerHTML = SAMPLE_ATTENDANCE.map((d) => `
    <tr>
      <td>${d.name}</td>
      <td>${d.dept}</td>
      <td><span class="badge ${d.status}">${d.status.replace("-", " ")}</span></td>
      <td>${d.shift}</td>
    </tr>
  `).join("");
}

// ---------------------------------------------------------------------
// Main load loop
// ---------------------------------------------------------------------

async function loadAll() {
  try {
    const summary = await getJSON("/dashboard/summary");
    setConn(true);
    renderStats(summary);
    renderAgentGrid(summary.agent_statuses);
    renderAgentsTable(summary.agent_statuses);
    renderMiniLogs(summary.recent_logs);
    renderFullLogs(summary.recent_logs);
    renderTasksTable(summary.recent_tasks);
  } catch (err) {
    setConn(false);
    console.error("Failed to load dashboard summary:", err);
  }
}


/* =========================================================================
   Voice Interface
   - Speech recognition: browser Web Speech API (SpeechRecognition). No
     server-side speech processing, no cloud API keys configured by this
     app. Availability/behavior depends on the browser (best supported in
     Chrome/Edge); Safari and Firefox support varies.
   - Text-to-speech: browser SpeechSynthesis API, fully client-side/offline.
   - Waveform: real microphone input visualized via Web Audio API
     (AnalyserNode), not a decorative animation.
   - Wake word "Jarvis" is checked in the transcript before any command is
     sent to the Manager. The Manager re-validates this server-side too.
   ========================================================================= */

const micButton = document.getElementById("micButton");
const voiceStatusDot = document.getElementById("voiceStatusDot");
const voiceStatusText = document.getElementById("voiceStatusText");
const transcriptText = document.getElementById("transcriptText");
const waveCanvas = document.getElementById("waveCanvas");
const responseBox = document.getElementById("responseBox");
const commandListEl = document.getElementById("commandList");

let recognition = null;
let isListening = false;
let audioContext = null;
let analyserNode = null;
let micStream = null;
let waveAnimationId = null;
let processingCommand = false;

const SpeechRecognitionImpl = window.SpeechRecognition || window.webkitSpeechRecognition;
const synth = window.speechSynthesis;

function setVoiceStatus(state, label) {
  voiceStatusDot.className = `status-dot ${state}`;
  voiceStatusText.textContent = label;
  micButton.classList.remove("listening", "processing");
  if (state === "listening") micButton.classList.add("listening");
  if (state === "processing") micButton.classList.add("processing");
}

// --- Waveform (real mic input via Web Audio API) ------------------------

async function startWaveform() {
  try {
    micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (err) {
    console.warn("Microphone access denied or unavailable for waveform:", err);
    return;
  }
  audioContext = new (window.AudioContext || window.webkitAudioContext)();
  const source = audioContext.createMediaStreamSource(micStream);
  analyserNode = audioContext.createAnalyser();
  analyserNode.fftSize = 256;
  source.connect(analyserNode);
  drawWaveform();
}

function stopWaveform() {
  if (waveAnimationId) cancelAnimationFrame(waveAnimationId);
  waveAnimationId = null;
  if (micStream) {
    micStream.getTracks().forEach((t) => t.stop());
    micStream = null;
  }
  if (audioContext) {
    audioContext.close().catch(() => {});
    audioContext = null;
  }
  clearCanvas();
}

function clearCanvas() {
  const ctx = waveCanvas.getContext("2d");
  ctx.clearRect(0, 0, waveCanvas.width, waveCanvas.height);
}

function drawWaveform() {
  const ctx = waveCanvas.getContext("2d");
  const bufferLength = analyserNode.frequencyBinCount;
  const dataArray = new Uint8Array(bufferLength);

  function render() {
    waveAnimationId = requestAnimationFrame(render);
    analyserNode.getByteFrequencyData(dataArray);

    ctx.clearRect(0, 0, waveCanvas.width, waveCanvas.height);
    const barCount = 48;
    const step = Math.floor(bufferLength / barCount);
    const barWidth = waveCanvas.width / barCount;
    const midY = waveCanvas.height / 2;

    for (let i = 0; i < barCount; i++) {
      const value = dataArray[i * step] / 255;
      const barHeight = Math.max(3, value * (waveCanvas.height * 0.85));
      const x = i * barWidth;
      const gradient = ctx.createLinearGradient(0, midY - barHeight / 2, 0, midY + barHeight / 2);
      gradient.addColorStop(0, "#66F7FF");
      gradient.addColorStop(1, "#00AEEF");
      ctx.fillStyle = gradient;
      ctx.fillRect(x + 1, midY - barHeight / 2, barWidth - 2, barHeight);
    }
  }
  render();
}

// --- Speech recognition (wake word + command capture) -------------------

function initRecognition() {
  if (!SpeechRecognitionImpl) return null;
  const rec = new SpeechRecognitionImpl();
  rec.continuous = true;
  rec.interimResults = true;
  rec.lang = "en-US";

  rec.onresult = (event) => {
    let interim = "";
    let final = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const chunk = event.results[i][0].transcript;
      if (event.results[i].isFinal) final += chunk;
      else interim += chunk;
    }
    const display = (final + " " + interim).trim();
    transcriptText.textContent = display || "—";

    if (final && !processingCommand) {
      handleTranscript(final.trim());
    }
  };

  rec.onerror = (event) => {
    console.error("Speech recognition error:", event.error);
    if (event.error === "no-speech") return;
    setVoiceStatus("error", `Recognition error: ${event.error}`);
  };

  rec.onend = () => {
    if (isListening) {
      // Browsers auto-stop recognition after silence; restart to stay "always listening".
      try { rec.start(); } catch (_) { /* already starting */ }
    }
  };

  return rec;
}

async function startVoiceListening() {
  if (!SpeechRecognitionImpl) {
    setVoiceStatus("error", "Speech recognition isn't supported in this browser. Try Chrome or Edge.");
    return;
  }
  isListening = true;
  recognition = recognition || initRecognition();
  try {
    recognition.start();
  } catch (_) { /* already started */ }
  await startWaveform();
  setVoiceStatus("listening", 'Listening for wake word "Jarvis"…');
  micButton.setAttribute("aria-pressed", "true");
}

function stopVoiceListening() {
  isListening = false;
  if (recognition) {
    try { recognition.stop(); } catch (_) { /* noop */ }
  }
  stopWaveform();
  setVoiceStatus("idle", 'Idle — click the mic and say "Jarvis"');
  micButton.setAttribute("aria-pressed", "false");
}

micButton.addEventListener("click", () => {
  if (isListening) stopVoiceListening();
  else startVoiceListening();
});

// --- Command dispatch to the Manager -------------------------------------

async function handleTranscript(transcript) {
  const wakeWordDetected = /\bjarvis\b/i.test(transcript);
  if (!wakeWordDetected) return; // keep listening silently until wake word heard

  processingCommand = true;
  setVoiceStatus("processing", "Processing command…");

  try {
    const res = await fetch("/voice/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript, wake_word_detected: true }),
    });
    const data = await res.json();
    renderVoiceResponse(data);
    speak(data.speech_text);
  } catch (err) {
    console.error("Voice command request failed:", err);
    renderVoiceResponse({
      intent: "unknown",
      success: false,
      error: "Could not reach the Manager Agent.",
      speech_text: "I couldn't reach the Manager Agent. Please check the connection.",
    });
    speak("I couldn't reach the Manager Agent. Please check the connection.");
  } finally {
    processingCommand = false;
    transcriptText.textContent = "—";
    if (isListening) setVoiceStatus("listening", 'Listening for wake word "Jarvis"…');
  }
}

function renderVoiceResponse(data) {
  // Try to render a rich, intent-specific visual for the JSON payload the
  // agent returned (data.agent_result). If there's no result to render
  // richly (unknown intent, failure, no data), fall back to the original
  // plain label/value rows exactly as before - this function's name,
  // signature, and fallback behavior are unchanged.
  const richHtml = renderRichVoiceResult(data);
  if (richHtml) {
    responseBox.innerHTML = richHtml;
    return;
  }

  const rows = [];
  rows.push(row("Intent", data.intent || "unknown"));
  if (data.agent) rows.push(row("Routed to", `${data.agent} agent`));
  rows.push(row("Success", data.success ? "yes" : "no"));
  if (data.error) rows.push(row("Error", data.error, true));
  rows.push(row("Spoken response", data.speech_text || "—", false, true));
  responseBox.innerHTML = rows.join("");
}

/* ------------------------------------------------------------------ *
 * RICH JARVIS RESPONSE RENDERING (Part 1 of the requested change)
 * Purely additive: builds nicer HTML for known intents when JSON data
 * is present, otherwise returns null so renderVoiceResponse() falls
 * back to the original plain rows. Nothing above this block is changed.
 * ------------------------------------------------------------------ */

function renderRichVoiceResult(data) {
  const intent = data.intent;
  const speechLine = `<div class="response-line speech"><span class="label">Spoken response</span><span class="value">${escapeHtml(data.speech_text || "—")}</span></div>`;

  if (!data.success) {
    if (intent === "emergency") {
      return `
        <div class="resp-card">
          <div class="resp-emergency">
            <span class="icon">⚠️</span>
            <div class="body">
              <span class="title">Emergency alert failed to send</span>
              <span class="detail">${escapeHtml(data.error || "Unknown error")}</span>
            </div>
          </div>
          ${speechLine}
        </div>`;
    }
    return null; // let the plain fallback show the error clearly
  }

  const result = data.agent_result;

  if (intent === "emergency") {
    return `
      <div class="resp-card">
        <div class="resp-emergency">
          <span class="icon">🚨</span>
          <div class="body">
            <span class="title">Emergency alert sent</span>
            <span class="detail">${escapeHtml(data.speech_text || "Staff have been notified.")}</span>
          </div>
        </div>
      </div>`;
  }

  if ((intent === "medicine_status" || intent === "stock_status") && Array.isArray(result)) {
    const rowsHtml = result.map((item) => {
      const name = item.name || item.medicine_name || item.item_name || "Unknown item";
      const qty = item.quantity ?? item.stock ?? "—";
      const low = !!item.is_low_stock;
      return `<div class="resp-inventory-row${low ? " low-stock" : ""}"><span>${escapeHtml(String(name))}</span><span class="qty">${escapeHtml(String(qty))}</span></div>`;
    }).join("");
    return `
      <div class="resp-card">
        <div class="resp-card-title">Medicine Inventory</div>
        <div class="resp-inventory">${rowsHtml || '<div class="resp-empty">No inventory records returned.</div>'}</div>
        ${speechLine}
      </div>`;
  }

  if (intent === "doctor_attendance" && Array.isArray(result)) {
    const rowsHtml = result.map((d) => `
      <tr>
        <td>${escapeHtml(String(d.name || d.doctor_name || "—"))}</td>
        <td>${escapeHtml(String(d.department || "—"))}</td>
        <td><span class="badge ${d.status === "on-duty" || d.status === "on_duty" ? "on-duty" : "off-duty"}">${escapeHtml(String(d.status || "—"))}</span></td>
      </tr>`).join("");
    return `
      <div class="resp-card">
        <div class="resp-card-title">Doctor Attendance</div>
        <div class="resp-table-wrap">
          <table class="resp-table">
            <thead><tr><th>Doctor</th><th>Department</th><th>Status</th></tr></thead>
            <tbody>${rowsHtml || '<tr><td colspan="3" class="resp-empty">No attendance records returned.</td></tr>'}</tbody>
          </table>
        </div>
        ${speechLine}
      </div>`;
  }

  if (intent === "queue_status") {
    const items = Array.isArray(result) ? result : (result ? [result] : []);
    const waiting = items.length || (result && result.waiting_patients) || "—";
    const avgWait = (result && (result.average_wait || result.avg_wait)) || "—";
    const token = (result && (result.current_token || result.token)) || "—";
    return `
      <div class="resp-card">
        <div class="resp-card-title">Queue Status</div>
        <div class="resp-metric-grid">
          <div class="resp-metric"><div class="m-label">Waiting Patients</div><div class="m-value">${escapeHtml(String(waiting))}</div></div>
          <div class="resp-metric"><div class="m-label">Average Wait</div><div class="m-value">${escapeHtml(String(avgWait))}</div></div>
          <div class="resp-metric"><div class="m-label">Current Token</div><div class="m-value">${escapeHtml(String(token))}</div></div>
        </div>
        ${speechLine}
      </div>`;
  }

  if (intent === "hospital_report" && result && typeof result === "object") {
    const metrics = [
      ["Beds Available", result.beds_available],
      ["Doctors On Duty", result.doctors_on_duty],
      ["Patients Today", result.patients_today],
      ["Critical Alerts", result.critical_alerts],
      ["Medicine Stock", result.medicine_stock],
      ["Average Wait", result.average_wait],
    ].filter(([, v]) => v !== undefined);
    if (!metrics.length) return null;
    const metricsHtml = metrics.map(([label, value]) => {
      const danger = label === "Critical Alerts" && Number(value) > 0;
      return `<div class="resp-metric${danger ? " danger" : ""}"><div class="m-label">${label}</div><div class="m-value">${escapeHtml(String(value))}</div></div>`;
    }).join("");
    return `
      <div class="resp-card">
        <div class="resp-card-title">Hospital Report</div>
        <div class="resp-metric-grid">${metricsHtml}</div>
        ${speechLine}
      </div>`;
  }

  if (intent === "check_room" && result && typeof result === "object") {
    const metrics = [
      ["Available Beds", result.available_beds ?? result.beds_available],
      ["Occupied Beds", result.occupied_beds],
      ["Emergency Rooms", result.emergency_rooms],
    ].filter(([, v]) => v !== undefined);
    if (!metrics.length) return null;
    const metricsHtml = metrics.map(([label, value]) =>
      `<div class="resp-metric"><div class="m-label">${label}</div><div class="m-value">${escapeHtml(String(value))}</div></div>`
    ).join("");
    return `
      <div class="resp-card">
        <div class="resp-card-title">Room Status</div>
        <div class="resp-metric-grid">${metricsHtml}</div>
        ${speechLine}
      </div>`;
  }

  return null; // unknown/unhandled shape - fall back to plain rows
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function row(label, value, isError = false, isSpeech = false) {
  return `
    <div class="response-line ${isError ? "error" : ""} ${isSpeech ? "speech" : ""}">
      <span class="label">${label}</span>
      <span class="value">${value}</span>
    </div>
  `;
}

function speak(text) {
  if (!synth || !text) return;
  synth.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 1.0;
  utterance.pitch = 1.0;
  utterance.onstart = () => setVoiceStatus("speaking", "Speaking…");
  utterance.onend = () => {
    if (isListening) setVoiceStatus("listening", 'Listening for wake word "Jarvis"…');
    else setVoiceStatus("idle", 'Idle — click the mic and say "Jarvis"');
  };
  synth.speak(utterance);
}

// --- Supported commands list ---------------------------------------------

async function loadSupportedCommands() {
  try {
    const commands = await getJSON("/voice/commands");
    commandListEl.innerHTML = commands.map((c) => `
      <li>
        <span class="cmd-name">${c.intent.replace(/_/g, " ")}</span>
        <span class="cmd-agent">${c.agent}</span>
      </li>
    `).join("");
  } catch (err) {
    commandListEl.innerHTML = `<li><span class="cmd-name">Could not load commands</span></li>`;
  }
}

loadSupportedCommands();

if (!SpeechRecognitionImpl) {
  setVoiceStatus("error", "Speech recognition isn't supported in this browser. Try Chrome or Edge.");
}

/* ------------------------------------------------------------------ *
 * VISUAL-ONLY ADDITIONS
 * Live header clock + Live Vision fullscreen toggle. Purely additive:
 * new IDs/elements only, nothing above is touched or renamed.
 * ------------------------------------------------------------------ */

function tickClock() {
  const el = document.getElementById("liveClock");
  if (!el) return;
  const now = new Date();
  el.textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}
tickClock();
setInterval(tickClock, 1000);

const visionFullscreenBtn = document.getElementById("visionFullscreenBtn");
if (visionFullscreenBtn) {
  visionFullscreenBtn.addEventListener("click", () => {
    const frame = document.getElementById("visionIframe");
    if (!frame) return;
    if (frame.requestFullscreen) frame.requestFullscreen().catch(() => {});
    else if (frame.webkitRequestFullscreen) frame.webkitRequestFullscreen();
  });
}

  /* ------------------------------------------------------------------ *
   * BOOT SEQUENCE
   * ------------------------------------------------------------------ */
  const BOOT_MESSAGES = [
    "Establishing secure uplink…",
    "Loading vision agents…",
    "Synchronizing hospital telemetry…",
    "Calibrating neon core…",
    "Ready.",
  ];

  function runBoot(onDone) {
    const bootEl = $("#boot");
    const barFill = $("#bootBarFill");
    const lines = $("#bootLines");
    const skipBtn = $("#bootSkip");
    let done = false;

    function finish() {
      if (done) return;
      done = true;
      bootEl.classList.add("is-hidden");
      setTimeout(onDone, reduceMotion ? 0 : 500);
    }

    if (reduceMotion) {
      finish();
      return;
    }

    const duration = 2000;
    const start = performance.now();
    let msgIndex = 0;
    lines.textContent = BOOT_MESSAGES[0];

    function frame(now) {
      const t = Math.min(1, (now - start) / duration);
      barFill.style.width = (t * 100).toFixed(1) + "%";

      const targetMsgIndex = Math.min(BOOT_MESSAGES.length - 1, Math.floor(t * BOOT_MESSAGES.length));
      if (targetMsgIndex !== msgIndex) {
        msgIndex = targetMsgIndex;
        lines.textContent = BOOT_MESSAGES[msgIndex];
      }

      if (t < 1 && !done) {
        requestAnimationFrame(frame);
      } else {
        finish();
      }
    }
    requestAnimationFrame(frame);
    skipBtn.addEventListener("click", finish);
  }
  runBoot(() => {
    renderHospitalOps();
    loadAll();
    setInterval(loadAll, 8000);
});

/* =========================================================================
   NEW: ADMIN DASHBOARD (Part 2 of the requested change)
   Purely additive. Every Add/Edit/Delete/Load call below goes through the
   Manager's existing POST /operations {action, payload} endpoint (see
   app/routers/orchestration.py + app/action_maps.py) - it does NOT invent
   any new backend routes. Where no real action exists (delete for any
   resource; the entire Patients and Hospital resources), the UI shows a
   TODO instead of faking a call.

   IMPORTANT FIELD-NAME CAVEAT: app/action_maps.py only tells us the
   (method, path) for each action, not the exact JSON field names the
   Operations Agent expects inside the payload (e.g. whether update_doctor
   wants "doctor_id" vs "id", "name" vs "doctor_name", etc.). The payload
   keys used below are best-guess snake_case field names based on the
   form labels requested. Verify/adjust them against the real Operations
   Agent schema before relying on Save in production - marked with TODO
   comments at each call site.
   ========================================================================= */

async function postOperationsAction(action, payload) {
  const res = await fetch("/operations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action, payload }),
  });
  if (!res.ok) throw new Error(`/operations (${action}) -> ${res.status}`);
  return res.json();
}

// Normalizes the Manager's combined response shape (see
// orchestrator.combine_response) down to just the underlying agent data,
// falling back gracefully if the shape differs.
function extractOpsData(response) {
  if (response && typeof response === "object" && "result" in response) {
    return response.result;
  }
  return response;
}

// --- Admin tab switching --------------------------------------------------

document.querySelectorAll(".admin-tab").forEach((tabBtn) => {
  tabBtn.addEventListener("click", () => {
    document.querySelectorAll(".admin-tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".admin-pane").forEach((p) => p.classList.remove("active"));
    tabBtn.classList.add("active");
    const key = tabBtn.dataset.adminTab;
    document.getElementById(`admin-${key}`)?.classList.add("active");
  });
});

// --- Doctors ----------------------------------------------------------

async function loadDoctors() {
  const tbody = document.querySelector("#doctorsTable tbody");
  tbody.innerHTML = `<tr><td colspan="7" class="table-empty">Loading…</td></tr>`;
  try {
    const response = await postOperationsAction("list_doctors", {});
    const doctors = extractOpsData(response) || [];
    if (!Array.isArray(doctors) || !doctors.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="table-empty">No doctors found.</td></tr>`;
      return;
    }
    tbody.innerHTML = doctors.map((d) => {
      const id = d.id ?? d.doctor_id ?? "";
      return `
        <tr>
          <td>${escapeHtml(d.name ?? d.doctor_name ?? "—")}</td>
          <td>${escapeHtml(d.department ?? "—")}</td>
          <td>${escapeHtml(d.shift ?? "—")}</td>
          <td><span class="badge ${d.status === "on-duty" || d.status === "on_duty" ? "on-duty" : "off-duty"}">${escapeHtml(d.status ?? "—")}</span></td>
          <td>${escapeHtml(d.phone ?? "—")}</td>
          <td>${escapeHtml(d.email ?? "—")}</td>
          <td>
            <button type="button" class="row-action-btn" data-edit-doctor='${escapeHtml(JSON.stringify(d))}'>Edit</button>
            <button type="button" class="row-action-btn danger" disabled title="No delete_doctor action exists in app/action_maps.py — TODO">Delete</button>
          </td>
        </tr>`;
    }).join("");

    tbody.querySelectorAll("[data-edit-doctor]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const d = JSON.parse(btn.dataset.editDoctor);
        document.getElementById("doctorId").value = d.id ?? d.doctor_id ?? "";
        document.getElementById("doctorName").value = d.name ?? d.doctor_name ?? "";
        document.getElementById("doctorDept").value = d.department ?? "";
        document.getElementById("doctorShift").value = d.shift ?? "morning";
        document.getElementById("doctorStatus").value = d.status ?? "on-duty";
        document.getElementById("doctorPhone").value = d.phone ?? "";
        document.getElementById("doctorEmail").value = d.email ?? "";
      });
    });
  } catch (err) {
    console.error("Failed to load doctors:", err);
    tbody.innerHTML = `<tr><td colspan="7" class="table-empty">Could not reach Operations Agent (list_doctors).</td></tr>`;
  }
}

document.getElementById("doctorForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  // TODO: confirm exact field names update_doctor expects (id key, etc.)
  const payload = {
    id: document.getElementById("doctorId").value || undefined,
    name: document.getElementById("doctorName").value,
    department: document.getElementById("doctorDept").value,
    shift: document.getElementById("doctorShift").value,
    status: document.getElementById("doctorStatus").value,
    phone: document.getElementById("doctorPhone").value,
    email: document.getElementById("doctorEmail").value,
  };
  try {
    await postOperationsAction("update_doctor", payload);
    document.getElementById("doctorForm").reset();
    document.getElementById("doctorId").value = "";
    await loadDoctors();
  } catch (err) {
    console.error("Failed to save doctor:", err);
    alert("Could not save doctor — Operations Agent unreachable or rejected the request.");
  }
});

document.getElementById("doctorResetBtn").addEventListener("click", () => {
  document.getElementById("doctorForm").reset();
  document.getElementById("doctorId").value = "";
});

document.getElementById("doctorsRefreshBtn").addEventListener("click", loadDoctors);

// --- Medicines ----------------------------------------------------------

async function loadMedicines() {
  const tbody = document.querySelector("#medicinesTable tbody");
  tbody.innerHTML = `<tr><td colspan="7" class="table-empty">Loading…</td></tr>`;
  try {
    const response = await postOperationsAction("list_inventory", {});
    const meds = extractOpsData(response) || [];
    if (!Array.isArray(meds) || !meds.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="table-empty">No inventory found.</td></tr>`;
      return;
    }
    tbody.innerHTML = meds.map((m) => {
      return `
        <tr>
          <td>${escapeHtml(m.name ?? m.medicine_name ?? "—")}</td>
          <td>${escapeHtml(m.category ?? "—")}</td>
          <td>${escapeHtml(String(m.quantity ?? m.stock ?? "—"))}</td>
          <td>${escapeHtml(String(m.minimum_stock ?? m.min_stock ?? "—"))}</td>
          <td>${escapeHtml(m.expiry ?? "—")}</td>
          <td>${escapeHtml(m.supplier ?? "—")}</td>
          <td>
            <button type="button" class="row-action-btn" data-edit-medicine='${escapeHtml(JSON.stringify(m))}'>Edit</button>
            <button type="button" class="row-action-btn danger" disabled title="No delete action exists in app/action_maps.py — TODO">Delete</button>
          </td>
        </tr>`;
    }).join("");

    tbody.querySelectorAll("[data-edit-medicine]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const m = JSON.parse(btn.dataset.editMedicine);
        document.getElementById("medicineId").value = m.id ?? m.medicine_id ?? "";
        document.getElementById("medicineName").value = m.name ?? m.medicine_name ?? "";
        document.getElementById("medicineCategory").value = m.category ?? "";
        document.getElementById("medicineStock").value = m.quantity ?? m.stock ?? "";
        document.getElementById("medicineMinStock").value = m.minimum_stock ?? m.min_stock ?? "";
        document.getElementById("medicineExpiry").value = m.expiry ?? "";
        document.getElementById("medicineSupplier").value = m.supplier ?? "";
      });
    });
  } catch (err) {
    console.error("Failed to load inventory:", err);
    tbody.innerHTML = `<tr><td colspan="7" class="table-empty">Could not reach Operations Agent (list_inventory).</td></tr>`;
  }
}

document.getElementById("medicineForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  // TODO: confirm exact field names update_inventory expects
  const payload = {
    id: document.getElementById("medicineId").value || undefined,
    name: document.getElementById("medicineName").value,
    category: document.getElementById("medicineCategory").value,
    quantity: Number(document.getElementById("medicineStock").value || 0),
    minimum_stock: Number(document.getElementById("medicineMinStock").value || 0),
    expiry: document.getElementById("medicineExpiry").value,
    supplier: document.getElementById("medicineSupplier").value,
  };
  try {
    await postOperationsAction("update_inventory", payload);
    document.getElementById("medicineForm").reset();
    document.getElementById("medicineId").value = "";
    await loadMedicines();
  } catch (err) {
    console.error("Failed to save medicine:", err);
    alert("Could not save medicine — Operations Agent unreachable or rejected the request.");
  }
});

document.getElementById("medicineResetBtn").addEventListener("click", () => {
  document.getElementById("medicineForm").reset();
  document.getElementById("medicineId").value = "";
});

document.getElementById("medicinesRefreshBtn").addEventListener("click", loadMedicines);

// --- Beds ----------------------------------------------------------

async function loadBeds() {
  const tbody = document.querySelector("#bedsTable tbody");
  tbody.innerHTML = `<tr><td colspan="5" class="table-empty">Loading…</td></tr>`;
  try {
    const response = await postOperationsAction("list_beds", {});
    const beds = extractOpsData(response) || [];
    if (!Array.isArray(beds) || !beds.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="table-empty">No beds found.</td></tr>`;
      return;
    }
    tbody.innerHTML = beds.map((b) => {
      return `
        <tr>
          <td>${escapeHtml(b.bed_number ?? b.number ?? "—")}</td>
          <td>${escapeHtml(b.ward ?? "—")}</td>
          <td><span class="badge ${b.status === "available" ? "online" : b.status === "emergency" ? "failed" : "running"}">${escapeHtml(b.status ?? "—")}</span></td>
          <td>${escapeHtml(b.patient ?? b.patient_name ?? "—")}</td>
          <td>
            <button type="button" class="row-action-btn" data-edit-bed='${escapeHtml(JSON.stringify(b))}'>Edit</button>
            <button type="button" class="row-action-btn danger" disabled title="No delete action exists in app/action_maps.py — TODO">Delete</button>
          </td>
        </tr>`;
    }).join("");

    tbody.querySelectorAll("[data-edit-bed]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const b = JSON.parse(btn.dataset.editBed);
        document.getElementById("bedId").value = b.id ?? b.bed_id ?? "";
        document.getElementById("bedNumber").value = b.bed_number ?? b.number ?? "";
        document.getElementById("bedWard").value = b.ward ?? "";
        document.getElementById("bedStatus").value = b.status ?? "available";
        document.getElementById("bedPatient").value = b.patient ?? b.patient_name ?? "";
      });
    });
  } catch (err) {
    console.error("Failed to load beds:", err);
    tbody.innerHTML = `<tr><td colspan="5" class="table-empty">Could not reach Operations Agent (list_beds).</td></tr>`;
  }
}

document.getElementById("bedForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  // TODO: confirm exact field names update_beds expects
  const payload = {
    id: document.getElementById("bedId").value || undefined,
    bed_number: document.getElementById("bedNumber").value,
    ward: document.getElementById("bedWard").value,
    status: document.getElementById("bedStatus").value,
    patient: document.getElementById("bedPatient").value,
  };
  try {
    await postOperationsAction("update_beds", payload);
    document.getElementById("bedForm").reset();
    document.getElementById("bedId").value = "";
    await loadBeds();
  } catch (err) {
    console.error("Failed to save bed:", err);
    alert("Could not save bed — Operations Agent unreachable or rejected the request.");
  }
});

document.getElementById("bedResetBtn").addEventListener("click", () => {
  document.getElementById("bedForm").reset();
  document.getElementById("bedId").value = "";
});

document.getElementById("bedsRefreshBtn").addEventListener("click", loadBeds);

// --- Queue (dynamic columns — schema not fully known, see panel-note) ---

async function loadQueue() {
  const thead = document.getElementById("queueTableHead");
  const tbody = document.querySelector("#queueTable tbody");
  tbody.innerHTML = `<tr><td class="table-empty">Loading…</td></tr>`;
  try {
    const response = await postOperationsAction("list_footfall", {});
    const rowsData = extractOpsData(response) || [];
    if (!Array.isArray(rowsData) || !rowsData.length) {
      thead.innerHTML = `<th>No data</th>`;
      tbody.innerHTML = `<tr><td class="table-empty">No queue entries found.</td></tr>`;
      return;
    }
    const columns = Object.keys(rowsData[0]);
    thead.innerHTML = columns.map((c) => `<th>${escapeHtml(c.replace(/_/g, " "))}</th>`).join("");
    tbody.innerHTML = rowsData.map((row) => `
      <tr>${columns.map((c) => `<td>${escapeHtml(String(row[c] ?? "—"))}</td>`).join("")}</tr>
    `).join("");
  } catch (err) {
    console.error("Failed to load queue:", err);
    thead.innerHTML = `<th>Error</th>`;
    tbody.innerHTML = `<tr><td class="table-empty">Could not reach Operations Agent (list_footfall).</td></tr>`;
  }
}

document.getElementById("queueRefreshBtn").addEventListener("click", loadQueue);

// --- Patients / Hospital: no backend action exists, so nothing is wired
// beyond the disabled Save buttons already declared in the HTML. See the
// TODO panel-notes in the Patients and Hospital tabs.

// --- Kick off initial Admin data loads (safe to call even if the Admin
// nav item is never clicked — tables just sit populated in the background,
// same lightweight pattern as loadSupportedCommands() above). ---
loadDoctors();
loadMedicines();
loadBeds();
loadQueue();