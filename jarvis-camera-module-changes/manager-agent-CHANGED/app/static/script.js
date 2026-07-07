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

// ---------------------------------------------------------------------
// Navigation
// ---------------------------------------------------------------------

const sectionTitles = {
  overview: "Overview",
  agents: "Agent Status",
  tasks: "Task Queue",
  logs: "Logs",
  hospital: "Hospital Operations",
  camera: "Camera",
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
// Camera page — displays the latest frame streamed by the Camera module
// ---------------------------------------------------------------------

function setChip(id, active) {
  document.getElementById(id).classList.toggle("is-active", !!active);
}

function renderCameraFrame(frame) {
  const wrap = document.getElementById("cameraFrameWrap");
  const img = document.getElementById("cameraFrameImg");

  img.src = `data:image/jpeg;base64,${frame.frame_base64}`;
  wrap.classList.add("has-frame");

  document.getElementById("cameraSource").textContent = `source: ${frame.source}`;
  document.getElementById("cameraReceivedAt").textContent =
    `received: ${fmtTime(frame.received_at)}`;

  setChip("chipPatient", frame.patient_detected);
  setChip("chipFall", frame.fall_detected);
  setChip("chipMedicine", frame.medicine_taken);
  setChip("chipDoctor", frame.doctor_present);
  setChip("chipEmergency", frame.emergency);
  document.getElementById("chipQueueValue").textContent = frame.queue_count ?? 0;

  document.getElementById("emergencyFlash").classList.toggle("active", !!frame.emergency);
}

function renderCameraHistory(history) {
  const tbody = document.querySelector("#cameraHistoryTable tbody");
  if (!history.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="table-empty">No detections received yet. Start the Camera module to begin streaming.</td></tr>`;
    return;
  }
  const yesNo = (v) => `<span class="badge ${v ? "online" : "unknown"}">${v ? "yes" : "no"}</span>`;
  tbody.innerHTML = history.map((h) => `
    <tr>
      <td>${fmtTime(h.received_at)}</td>
      <td>${yesNo(h.patient_detected)}</td>
      <td>${h.fall_detected ? '<span class="badge offline">fall</span>' : yesNo(false)}</td>
      <td>${yesNo(h.medicine_taken)}</td>
      <td>${yesNo(h.doctor_present)}</td>
      <td>${h.queue_count}</td>
      <td>${h.emergency ? '<span class="badge offline">emergency</span>' : yesNo(false)}</td>
    </tr>
  `).join("");
}

async function loadCamera() {
  try {
    const frame = await getJSON("/camera/latest");
    renderCameraFrame(frame);
  } catch (err) {
    // 404 until the Camera module sends its first frame - not an error state.
  }
  try {
    const history = await getJSON("/camera/history?limit=20");
    renderCameraHistory(history);
  } catch (err) {
    console.error("Failed to load camera history:", err);
  }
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
  await loadCamera();
}

renderHospitalOps();
loadAll();
setInterval(loadAll, 8000);

// Camera frames arrive roughly once per second from the Camera module,
// so refresh the Camera page independently at a faster cadence than the
// rest of the dashboard (which polls every 8s above).
setInterval(loadCamera, 1500);
