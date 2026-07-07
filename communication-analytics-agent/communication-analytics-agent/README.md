# Communication & Analytics Agent

A production-ready dual-agent healthcare operations platform built with **FastAPI**, **Gemini API**, **Twilio**, and **Pandas**.

It combines two cooperating agents behind one REST API and one live dashboard:

| Agent | Responsibility |
|---|---|
| **Communication Agent** | Medicine reminders, voice reminder calls, emergency calls, SMS, WhatsApp alerts |
| **Analytics Agent** | District reports, demand/medicine/patient forecasting, hospital performance scoring, dashboard JSON |

---

## 1. Features

### Communication Agent
- **Medicine Reminder** — personalized reminder text (Gemini) delivered via SMS, WhatsApp, Voice, or `auto` (WhatsApp with automatic SMS fallback).
- **Voice Reminder** — outbound Twilio call that reads the reminder aloud via TwiML `<Say>` (no audio hosting required).
- **Emergency Calls** — one call triggers a full fan-out: urgent voice call → SMS → WhatsApp to the patient, optional additional contacts, and automatic escalation to configured control-room/ambulance numbers.
- **SMS** — direct transactional SMS via Twilio.
- **WhatsApp Alerts** — Twilio WhatsApp Business messaging.

### Analytics Agent
- **District Reports** — daily/weekly statistical rollups with a Gemini-generated executive narrative (with a deterministic rule-based fallback when no Gemini key is set).
- **Demand Forecast** — trend + weekday-seasonality forecast per medicine per district.
- **Medicine Forecast** — same engine, filterable to a single medicine; returns a recommended restock quantity with a 15% safety buffer.
- **Patient Forecast** — forecasts daily patient inflow per district and flags top conditions and a recommended staffing buffer.
- **Hospital Performance Score** — composite 0–100 score & letter grade (A–D) from six weighted metrics: bed occupancy, wait time, patient satisfaction, staffing ratio, equipment uptime, readmission rate.

### Outputs
- **Daily reports** — persisted as timestamped JSON under `reports/`.
- **Weekly reports** — same, on a 7-day rolling window.
- **District dashboard JSON** — `reports/district_dashboard.json`, refreshed on startup and every 6 hours by the built-in scheduler.
- **Modern dashboard** — dark "control room" UI with live Chart.js charts and an in-browser action console to trigger reminders/emergencies.

### REST APIs
| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/remind` | Send a medicine reminder (sms / whatsapp / voice / auto) |
| `POST` | `/api/v1/remind/voice` | Force a voice-call reminder |
| `POST` | `/api/v1/emergency` | Trigger the emergency communication workflow |
| `POST` | `/api/v1/forecast` | Run demand / medicine / patient / hospital_score / all forecasts |
| `POST` | `/api/v1/report` | Generate a daily / weekly / district_dashboard report |
| `GET` | `/api/v1/dashboard` | Fetch the latest district dashboard JSON |
| `GET` | `/api/v1/districts` | List available districts |
| `GET` | `/health` | Health / configuration check |
| `GET` | `/` | Serves the dashboard UI |

Interactive OpenAPI docs are available at `/docs` and `/redoc` once the server is running.

---

## 2. Project Structure

```
communication-analytics-agent/
├── app/
│   ├── main.py                     # FastAPI app, routes, scheduler
│   ├── config.py                   # Settings (env-driven)
│   ├── agents/
│   │   ├── communication_agent.py  # SMS / WhatsApp / Voice / Emergency
│   │   └── analytics_agent.py      # Reports, forecasts, dashboard builder
│   ├── services/
│   │   ├── twilio_service.py       # Twilio REST wrapper (SMS/WhatsApp/Voice)
│   │   ├── gemini_service.py       # Gemini text generation + fallback
│   │   └── forecast_service.py     # Pandas/Numpy forecasting engine
│   ├── models/
│   │   └── schemas.py              # Pydantic request/response models
│   ├── utils/
│   │   └── logger.py               # Loguru logger config
│   └── data/                       # Seed datasets (patients, medicines, hospitals, districts)
├── dashboard/
│   ├── index.html
│   ├── style.css
│   └── script.js
├── reports/                        # Generated daily/weekly reports + dashboard JSON
├── tests/
│   └── test_api.py
├── requirements.txt
├── .env.example
├── run.py
└── README.md
```

---

## 3. Setup

### 3.1 Prerequisites
- Python 3.10+
- A Twilio account (SID, Auth Token, SMS/Voice/WhatsApp-enabled numbers) — optional for local dev
- A Gemini API key — optional for local dev

### 3.2 Install

```bash
git clone <this-repo>
cd communication-analytics-agent
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# edit .env with your real Twilio / Gemini credentials
```

### 3.3 Run

```bash
python run.py
# or
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open the dashboard at **http://localhost:8000/** and the API docs at **http://localhost:8000/docs**.

> **No credentials? No problem.** If `TWILIO_ACCOUNT_SID`/`TWILIO_AUTH_TOKEN` or `GEMINI_API_KEY` are left blank, the Communication Agent runs in **simulation mode** (messages are logged instead of sent, responses are flagged `status: "simulated"`) and the Analytics Agent falls back to deterministic rule-based narrative summaries. All endpoints stay fully functional end-to-end.

### 3.4 Authentication
State-changing endpoints (`/api/v1/remind`, `/api/v1/emergency`, `/api/v1/forecast`, `/api/v1/report`) require an `X-API-Key` header matching the `API_KEY` value in your `.env`. The dashboard's Action Console has a field to enter this key.

---

## 4. Example Requests

**Medicine reminder (auto channel):**
```bash
curl -X POST http://localhost:8000/api/v1/remind \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me-super-secret-api-key" \
  -d '{
        "patient_name": "Ramesh Kumar",
        "phone": "+919876543210",
        "medicine_name": "Metformin 500mg",
        "dosage": "1 tablet",
        "scheduled_time": "08:00 AM",
        "channel": "auto"
      }'
```

**Emergency:**
```bash
curl -X POST http://localhost:8000/api/v1/emergency \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me-super-secret-api-key" \
  -d '{
        "patient_name": "Sita Devi",
        "phone": "+919876543299",
        "reason": "Severe chest pain, difficulty breathing",
        "location": "12 MG Road, Bengaluru",
        "additional_contacts": ["+919876500001"]
      }'
```

**Forecast (medicine demand, 14 days, one district):**
```bash
curl -X POST http://localhost:8000/api/v1/forecast \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me-super-secret-api-key" \
  -d '{"forecast_type": "demand", "district": "Bengaluru Urban", "days_ahead": 14}'
```

**Weekly district report:**
```bash
curl -X POST http://localhost:8000/api/v1/report \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me-super-secret-api-key" \
  -d '{"report_type": "weekly", "district": "Mysuru", "include_narrative": true}'
```

---

## 5. Data

Sample seed data (4 months of synthetic-but-realistic daily records across 5 Karnataka districts) ships under `app/data/`:
- `patients.csv` — visit-level records (district, condition, date, demographics)
- `medicines.csv` — daily dispensing volumes per medicine per district
- `hospitals.csv` — operational metrics per hospital (occupancy, wait time, satisfaction, staffing, uptime, readmissions)
- `districts.csv` — district metadata (population, PHC/hospital counts)

Replace these CSVs (same schema) with your real data source, or point `DATA_DIR` in `.env` at a different directory, to go into production.

---

## 6. Forecasting Methodology

Each time series (patient visits, medicine units) is decomposed into:
1. **Trend** — linear fit via `numpy.polyfit` over the historical daily series.
2. **Weekly seasonality** — average residual per weekday (captures e.g. lower Sunday footfall).

`forecast(t) = trend(t) + seasonal_component[weekday(t)]`

This explainable trend+seasonal baseline requires no training pipeline or external ML service, is fast enough to compute on request, and is a well-understood technique for operational planning. Hospital performance uses a weighted composite of six normalized sub-scores (see `forecast_service.py::hospital_performance_score`).

---

## 7. Scheduler

An in-process APScheduler instance (toggle with `ENABLE_SCHEDULER`) automatically:
- Generates the **daily** report at `DAILY_REPORT_HOUR`
- Generates the **weekly** report at `WEEKLY_REPORT_WEEKDAY` / `WEEKLY_REPORT_HOUR`
- Refreshes `reports/district_dashboard.json` every 6 hours (and once at startup)

---

## 8. Testing

```bash
pytest -v
```

Covers health checks, dashboard JSON, district listing, API-key enforcement, reminder/emergency simulation, and all forecast/report types.

---

## 9. Production Notes

- Put a real secret in `API_KEY` and serve behind HTTPS/TLS (e.g. via a reverse proxy such as Nginx or a managed load balancer).
- Twilio phone numbers must be SMS/Voice/WhatsApp-enabled and approved for your target country.
- For WhatsApp outside the Twilio sandbox, you'll need an approved WhatsApp Business sender and message templates for session-initiated messages.
- Swap the CSV data sources for a real database (Postgres, etc.) by re-implementing the `load_*` methods in `forecast_service.py` — the rest of the pipeline (agents, API, dashboard) is unaffected.
- Consider a message queue (e.g. Celery/RQ) in front of the Communication Agent if reminder volume is very high, to decouple request latency from Twilio API latency.
