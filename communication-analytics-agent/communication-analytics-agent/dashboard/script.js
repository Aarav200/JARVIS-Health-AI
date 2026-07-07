// ============================================================
// Command Console — dashboard logic
// ============================================================
const API_BASE = window.location.origin;

const chartRefs = {};
let dashboardData = null;

const teal = "#2FD9A8";
const coral = "#FF6B57";
const amber = "#F5B942";
const muted = "#82A0AA";
const gridColor = "rgba(130,160,170,0.12)";

Chart.defaults.color = muted;
Chart.defaults.font.family = "'IBM Plex Mono', monospace";
Chart.defaults.font.size = 11;

function apiKeyHeaders() {
  const key = document.getElementById("api-key-input").value.trim();
  const headers = { "Content-Type": "application/json" };
  if (key) headers["X-API-Key"] = key;
  return headers;
}

function setStatus(online) {
  const dot = document.getElementById("status-dot");
  dot.classList.toggle("offline", !online);
}

async function fetchDashboard() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/dashboard`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    dashboardData = await res.json();
    setStatus(true);
    populateDistrictSelect(dashboardData.districts.map(d => d.district));
    renderForDistrict(currentDistrict());
    document.getElementById("last-updated").textContent =
      "Last updated: " + new Date(dashboardData.generated_at).toLocaleString();
  } catch (err) {
    console.error("Dashboard fetch failed", err);
    setStatus(false);
  }
}

function populateDistrictSelect(districts) {
  const select = document.getElementById("district-select");
  const existing = new Set(Array.from(select.options).map(o => o.value));
  districts.forEach(d => {
    if (!existing.has(d)) {
      const opt = document.createElement("option");
      opt.value = d;
      opt.textContent = d;
      select.appendChild(opt);
    }
  });
}

function currentDistrict() {
  return document.getElementById("district-select").value;
}

function findDistrictEntry(district) {
  if (!dashboardData) return null;
  if (district === "all") return null;
  return dashboardData.districts.find(d => d.district === district) || null;
}

function aggregateAll() {
  // Aggregate simple totals across all districts for the "all" view
  const districts = dashboardData.districts;
  const totalPatients = districts.reduce((s, d) => s + (d.statistics.total_patients || 0), 0);
  const totalMedUnits = districts.reduce((s, d) => s + (d.statistics.total_medicine_units || 0), 0);
  const avgScore = (
    districts.reduce((s, d) => s + (d.statistics.avg_hospital_score || 0), 0) / (districts.length || 1)
  ).toFixed(1);

  const conditionCounts = {};
  districts.forEach(d => {
    const c = d.statistics.top_condition;
    if (c && c !== "N/A") conditionCounts[c] = (conditionCounts[c] || 0) + 1;
  });

  const medCounts = {};
  districts.forEach(d => {
    (d.medicine_demand_forecast || []).forEach((m, idx) => {
      medCounts[m] = (medCounts[m] || 0) + (5 - idx);
    });
  });

  return { totalPatients, totalMedUnits, avgScore, conditionCounts, medCounts, districts };
}

function renderForDistrict(district) {
  if (!dashboardData) return;
  const entry = findDistrictEntry(district);

  if (entry) {
    renderKPIs(entry.statistics);
    renderPatientForecast(entry.patient_forecast_next_7_days, entry.district);
    renderHospitalScore([entry], true);
    renderMedicineDemand(entry.medicine_demand_forecast.map((m, i) => [m, 5 - i]));
    renderConditions({ [entry.statistics.top_condition]: entry.statistics.total_patients });
    renderDistrictCompare(dashboardData.districts);
  } else {
    const agg = aggregateAll();
    renderKPIs({
      total_patients: agg.totalPatients,
      total_medicine_units: agg.totalMedUnits,
      avg_hospital_score: agg.avgScore,
      top_condition: Object.keys(agg.conditionCounts).sort((a,b)=>agg.conditionCounts[b]-agg.conditionCounts[a])[0] || "N/A",
      trend: "aggregated across all districts",
    });
    // combine forecast series from first district with data as illustrative aggregate line
    const sample = dashboardData.districts.find(d => (d.patient_forecast_next_7_days || []).length);
    renderPatientForecast(sample ? sample.patient_forecast_next_7_days : [], "All Districts (sample trend)");
    renderHospitalScore(dashboardData.districts, false);
    renderMedicineDemand(Object.entries(agg.medCounts).sort((a,b)=>b[1]-a[1]).slice(0,6));
    renderConditions(agg.conditionCounts);
    renderDistrictCompare(dashboardData.districts);
  }
}

function renderKPIs(stats) {
  document.getElementById("kpi-patients").textContent = stats.total_patients ?? "—";
  document.getElementById("kpi-patients-trend").textContent = stats.trend || "—";
  document.getElementById("kpi-medicine").textContent = stats.total_medicine_units ?? "—";
  document.getElementById("kpi-medicine-trend").textContent = "Top: " + (stats.top_medicine || "—");
  document.getElementById("kpi-hscore").textContent = (stats.avg_hospital_score ?? "—") + (stats.avg_hospital_score !== undefined ? "/100" : "");
  document.getElementById("kpi-hscore-trend").textContent = stats.hospitals_evaluated ? `${stats.hospitals_evaluated} hospitals evaluated` : "—";
  document.getElementById("kpi-condition").textContent = stats.top_condition || "—";
}

function upsertChart(id, config) {
  const ctx = document.getElementById(id).getContext("2d");
  if (chartRefs[id]) {
    chartRefs[id].destroy();
  }
  chartRefs[id] = new Chart(ctx, config);
}

function renderPatientForecast(forecast, label) {
  const labels = (forecast || []).map(f => f.date.slice(5));
  const values = (forecast || []).map(f => f.forecast);
  upsertChart("patientForecastChart", {
    type: "line",
    data: {
      labels,
      datasets: [{
        label: `Projected patients — ${label}`,
        data: values,
        borderColor: teal,
        backgroundColor: "rgba(47,217,168,0.12)",
        fill: true,
        tension: 0.35,
        pointRadius: 3,
        pointBackgroundColor: teal,
      }]
    },
    options: {
      plugins: { legend: { labels: { color: muted } } },
      scales: {
        x: { grid: { color: gridColor } },
        y: { grid: { color: gridColor }, beginAtZero: true }
      }
    }
  });
}

function renderHospitalScore(entries, singleDistrict) {
  let labels = [];
  let scores = [];
  if (singleDistrict) {
    const hospitals = entries[0].hospital_performance.hospitals || [];
    labels = hospitals.map(h => h.hospital_name);
    scores = hospitals.map(h => h.composite_score);
  } else {
    labels = entries.map(e => e.district);
    scores = entries.map(e => e.statistics.avg_hospital_score);
  }
  upsertChart("hospitalScoreChart", {
    type: "bar",
    data: {
      labels,
      datasets: [{
        label: "Performance score",
        data: scores,
        backgroundColor: scores.map(s => s >= 70 ? teal : s >= 55 ? amber : coral),
        borderRadius: 4,
      }]
    },
    options: {
      indexAxis: "y",
      plugins: { legend: { display: false } },
      scales: {
        x: { min: 0, max: 100, grid: { color: gridColor } },
        y: { grid: { display: false } }
      }
    }
  });
}

function renderMedicineDemand(pairs) {
  upsertChart("medicineDemandChart", {
    type: "bar",
    data: {
      labels: pairs.map(p => p[0]),
      datasets: [{
        label: "Priority weight",
        data: pairs.map(p => p[1]),
        backgroundColor: amber,
        borderRadius: 4,
      }]
    },
    options: {
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { autoSkip: false, maxRotation: 30, minRotation: 20 } },
        y: { grid: { color: gridColor } }
      }
    }
  });
}

function renderConditions(conditionCounts) {
  const labels = Object.keys(conditionCounts);
  const values = Object.values(conditionCounts);
  upsertChart("conditionChart", {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data: values.length ? values : [1],
        backgroundColor: [teal, coral, amber, "#5B8DEF", "#B279DB", "#4FB6C4"],
        borderColor: "#0F2530",
        borderWidth: 2,
      }]
    },
    options: {
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10, padding: 12 } } }
    }
  });
}

function renderDistrictCompare(districts) {
  upsertChart("districtCompareChart", {
    type: "bar",
    data: {
      labels: districts.map(d => d.district),
      datasets: [{
        label: "Avg hospital score",
        data: districts.map(d => d.statistics.avg_hospital_score),
        backgroundColor: teal,
        borderRadius: 4,
      }, {
        label: "Total patients (7d)",
        data: districts.map(d => d.statistics.total_patients),
        backgroundColor: "rgba(255,255,255,0.15)",
        borderRadius: 4,
        yAxisID: "y1",
      }]
    },
    options: {
      plugins: { legend: { labels: { color: muted } } },
      scales: {
        y: { position: "left", grid: { color: gridColor }, title: { display: true, text: "Score", color: muted } },
        y1: { position: "right", grid: { display: false }, title: { display: true, text: "Patients", color: muted } },
        x: { grid: { display: false } }
      }
    }
  });
}

// ---------------- Action Console: forms ----------------
function formToJSON(form) {
  const data = {};
  new FormData(form).forEach((v, k) => { if (v !== "") data[k] = v; });
  return data;
}

document.getElementById("remind-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const out = document.getElementById("remind-out");
  out.textContent = "Sending...";
  try {
    const res = await fetch(`${API_BASE}/api/v1/remind`, {
      method: "POST",
      headers: apiKeyHeaders(),
      body: JSON.stringify(formToJSON(e.target)),
    });
    const data = await res.json();
    out.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    out.textContent = "Error: " + err.message;
  }
});

document.getElementById("emergency-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const out = document.getElementById("emergency-out");
  out.textContent = "Triggering emergency workflow...";
  try {
    const res = await fetch(`${API_BASE}/api/v1/emergency`, {
      method: "POST",
      headers: apiKeyHeaders(),
      body: JSON.stringify(formToJSON(e.target)),
    });
    const data = await res.json();
    out.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    out.textContent = "Error: " + err.message;
  }
});

document.getElementById("district-select").addEventListener("change", () => renderForDistrict(currentDistrict()));
document.getElementById("refresh-btn").addEventListener("click", fetchDashboard);

fetchDashboard();
setInterval(fetchDashboard, 5 * 60 * 1000); // auto-refresh every 5 minutes
