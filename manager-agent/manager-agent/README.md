# JARVIS Health AI — Manager Agent

A pure **orchestration layer** for a multi-agent healthcare AI system. The
Manager Agent receives requests, decides which specialized agent should
handle them, calls that agent's REST API, and returns a combined JSON
response. It contains **no business logic** of its own.

This repository builds **only** the Manager Agent. The Vision, Operations,
Communication, and Analytics agents are expected to run as their own
independent services, each exposing:

- `POST /execute` — do the actual work, given `{ request_id, payload, metadata }`
- `GET /health` — return 2xx if healthy

The Manager Agent talks to them purely over REST; swap any of the four
downstream URLs and the Manager doesn't need to change at all.

## Architecture

```
                        ┌─────────────────────────┐
                        │      Manager Agent       │
                        │  (this repository)       │
                        │                          │
   User / UI  ───────▶  │  1. Receive request      │
                        │  2. Determine agent       │
                        │  3. Call agent REST API   │
                        │  4. Combine response      │
                        │  5. Return final JSON     │
                        └────────────┬─────────────┘
                                     │  REST (httpx, async)
              ┌──────────────┬──────┴────────┬───────────────┐
              ▼              ▼               ▼               ▼
        ┌───────────┐  ┌───────────┐  ┌──────────────┐  ┌───────────┐
        │  Vision   │  │Operations │  │Communication │  │ Analytics │
        │  Agent    │  │  Agent    │  │    Agent     │  │  Agent    │
        │ (separate │  │ (separate │  │  (separate   │  │ (separate │
        │  service) │  │  service) │  │   service)   │  │  service) │
        └───────────┘  └───────────┘  └──────────────┘  └───────────┘
```

**Manager never contains business logic.** It doesn't process images,
schedule staff, draft messages, or compute analytics — it only knows *who*
to call and *how* to reach them.

## Folder structure

```
manager-agent/
├── app/
│   ├── main.py                 # FastAPI app, lifespan, router wiring
│   ├── config.py               # Settings loaded from environment (.env)
│   ├── models.py                # Pydantic schemas (requests/responses/records)
│   ├── state.py                 # In-memory task queue / logs / agent status
│   ├── clients.py               # Async REST clients to downstream agents
│   ├── orchestrator.py          # Routing decisions + dispatch + combine
│   ├── routers/
│   │   ├── orchestration.py     # POST /vision /operations /communication /analytics /orchestrate
│   │   ├── health.py            # GET /health
│   │   ├── agents.py            # GET /agents
│   │   ├── tasks.py             # GET /tasks
│   │   ├── logs.py              # GET /logs
│   │   └── dashboard.py         # GET /dashboard/summary
│   └── static/
│       ├── index.html           # Dark-mode healthcare dashboard UI
│       ├── style.css
│       └── script.js
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## Requirements

- Python 3.11+

## Setup

```bash
cd manager-agent
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and point the four `*_AGENT_URL` variables at wherever your
Vision, Operations, Communication, and Analytics agents actually run.

## Running

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Then open:

- Dashboard UI: http://localhost:8000/
- Swagger docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Docker

```bash
docker build -t jarvis-manager-agent .
docker run -p 8000:8000 --env-file .env jarvis-manager-agent
```

Or see `docker-compose.yml` for a composition alongside placeholder
services for the four downstream agents.

## API Endpoints

### Orchestration (the four required gateways)

| Method | Path              | Description                                    |
|--------|-------------------|-------------------------------------------------|
| POST   | `/vision`         | Forward a request to the Vision Agent            |
| POST   | `/operations`     | Forward a request to the Operations Agent        |
| POST   | `/communication`  | Forward a request to the Communication Agent     |
| POST   | `/analytics`      | Forward a request to the Analytics Agent         |
| POST   | `/orchestrate`    | Manager decides the agent from a freeform request |

Request body for the four direct endpoints:

```json
{
  "request_id": "optional-uuid-auto-generated-if-omitted",
  "payload": { "any": "domain-specific data for that agent" },
  "priority": 5,
  "metadata": { "source": "dashboard" }
}
```

Request body for `/orchestrate`:

```json
{
  "user_request": "Schedule a follow-up notification for room 214",
  "payload": { "room": 214, "note_type": "follow-up" },
  "priority": 3
}
```

Response shape (identical across all five endpoints):

```json
{
  "task_id": "5b1e...",
  "agent": "communication",
  "status": "completed",
  "success": true,
  "result": { "...": "whatever the downstream agent returned" },
  "error": null,
  "latency_ms": 42.7,
  "routed_by": "manager-direct",
  "created_at": "2026-07-06T10:15:00.000Z",
  "completed_at": "2026-07-06T10:15:00.043Z"
}
```

If the downstream agent is unreachable or errors, the Manager returns
HTTP 502 with the same JSON shape, `success: false`, and a populated
`error` field — it never crashes or hangs indefinitely (bounded retries +
timeouts, see `.env`).

### Dashboard & observability

| Method | Path                | Description                                             |
|--------|---------------------|----------------------------------------------------------|
| GET    | `/dashboard/summary`| Aggregated payload the UI polls (agents + tasks + logs)  |
| GET    | `/health`           | Manager health + fresh poll of all four agents           |
| GET    | `/health/live`      | Liveness probe (manager only)                             |
| GET    | `/health/ready`     | Readiness probe (manager only)                            |
| GET    | `/agents`           | Cached status of all four agents                          |
| GET    | `/agents/{name}`    | Status of a single agent (`vision`/`operations`/`communication`/`analytics`) |
| POST   | `/agents/refresh`   | Force an immediate re-poll of all agents                  |
| GET    | `/tasks`            | Recent task history                                        |
| GET    | `/tasks/{task_id}`  | A single task's full record                                |
| GET    | `/tasks/queue/depth`| Current queue depth + status counts                        |
| GET    | `/logs`             | Recent orchestration logs (filterable by `?level=`)         |

## How routing works

`POST /vision`, `/operations`, `/communication`, and `/analytics` are
**explicit** — the caller already knows which agent it wants.

`POST /orchestrate` is **implicit** — the Manager runs a transparent,
keyword-based classifier (`app/orchestrator.py::determine_agent`) over the
`user_request` text to pick an agent, then dispatches exactly like the
direct endpoints. This is routing logic (*which* agent), never business
logic (*how* the agent does its job) — that distinction is the whole
point of a Manager Agent.

## Dashboard UI

The bundled dashboard (served at `/`) is a dark-mode, clinical-monitor
themed single-page app with:

- **Overview** — live agent health + task counters + recent logs, polling
  `/dashboard/summary` every 8 seconds.
- **Agent Status** — full table of all four agents, base URLs, latency,
  and consecutive-failure counts.
- **Task Queue** — recent task history with status badges.
- **Logs** — full scrolling log feed.
- **Hospital Ops** — illustrative hospital cards, patient alerts, medicine
  alerts, and doctor attendance widgets. These render clearly-labeled
  **sample data** in this repo, since that domain data is actually produced
  by the Vision/Operations/Communication/Analytics agents, not the Manager.
  Once those agents are live and returning structured payloads through
  `/vision`, `/operations`, etc., wire their `result` fields into these
  widgets in `app/static/script.js`.

## Design notes

- **Async everywhere.** All downstream calls use `httpx.AsyncClient` under
  `asyncio`, and agent health checks run concurrently via
  `asyncio.gather` (see `refresh_all_agent_statuses`).
- **Bounded resilience.** Every downstream call has a timeout and a small
  number of retries with linear backoff (configurable in `.env`). The
  Manager never blocks indefinitely on a stuck agent.
- **In-memory state.** Task queue, task history, logs, and agent status
  live in a single process-wide `ManagerState` instance
  (`app/state.py`), bounded by `MAX_LOG_ENTRIES` / `MAX_TASK_HISTORY` so
  memory usage stays flat. Swap this for Redis/Postgres if you need
  durability across restarts or multiple Manager replicas — the rest of
  the app only depends on the `ManagerState` interface.
- **No domain logic.** `app/orchestrator.py` never parses image bytes,
  never builds a message template, never computes a statistic. It routes,
  dispatches, tracks, and combines — nothing else.

## Extending

To add a fifth agent (e.g. a future "Billing Agent"):

1. Add its base URL + paths to `Settings` in `app/config.py` and `.env.example`.
2. Add it to the `AgentName` enum in `app/models.py`.
3. Register its URL/paths in the lookup dicts in `app/clients.py`.
4. Add a `POST /billing` route in `app/routers/orchestration.py` mirroring
   the existing four.
5. (Optional) Add keywords for it to `_ROUTING_KEYWORDS` in
   `app/orchestrator.py` so `/orchestrate` can route to it automatically.

No other file needs to change — the task queue, logging, health checks,
and dashboard all work generically off the `AgentName` enum.
