# PHC Operations Agent

A production-ready backend service for managing day-to-day operations across
Primary Health Centres (PHCs): medicine inventory, bed capacity, doctor
attendance, diagnostic test availability, and patient footfall — with
automated **low-stock alerting** and **cross-PHC redistribution
recommendations**.

Built with **Python, FastAPI, SQLite, and Pandas**.

---

## 1. Features

| Responsibility                  | Description |
|----------------------------------|--------------|
| Medicine Inventory                | Track stock, unit, and reorder level per medicine, per PHC |
| Bed Management                    | Track total/occupied/available beds and occupancy rate per PHC |
| Doctor Attendance                 | Track daily doctor attendance (present / absent / on leave) by shift |
| Test Availability                 | Track which diagnostic tests are available at each PHC and turnaround time |
| Patient Footfall                  | Log daily patient visit counts by department per PHC |
| Low Stock Alerts                  | Pandas-powered detection of medicines at/below reorder level, ranked by severity |
| Redistribution Recommendation     | Pandas-powered matching of PHCs with surplus stock to PHCs running low, preferring the same district |
| Dashboard                         | Aggregated summary "cards" for a front-end operations dashboard |

### Example: Redistribution Recommendation

> PHC A has 10 strips of Paracetamol left (reorder level: 40) → **LOW STOCK**.
> A nearby PHC (same district) has 100+ strips available, well above its own
> reorder level.
> → The engine recommends transferring surplus stock from the nearby PHC to
> PHC A, and exposes this via `GET /api/v1/alerts/redistribution`.

This exact scenario is included in the seed data — PHC A (Whitefield) is
critically low on Paracetamol while PHC B (Yelahanka, same district,
Bengaluru Urban) holds a large surplus.

---

## 2. Tech Stack

- **Python 3.11+**
- **FastAPI** — REST API framework, auto-generated OpenAPI docs
- **SQLite** — embedded relational database (`sqlite3` standard library, no ORM)
- **Pandas** — analytics engine for low-stock detection and redistribution matching
- **Pydantic** — request/response validation and serialization
- **Uvicorn** — ASGI server

---

## 3. Project Structure

```
operations-agent/
├── app/
│   ├── main.py                  # FastAPI app, startup hooks, router registration
│   ├── config.py                # Environment-driven settings
│   ├── database.py               # SQLite connection + schema (DDL)
│   ├── deps.py                    # Shared FastAPI dependencies (DB session)
│   ├── schemas.py                 # Pydantic request/response models
│   ├── crud.py                    # Data-access layer (raw SQL)
│   ├── seed.py                    # Sample data seeding (5 PHCs, realistic data)
│   ├── routers/
│   │   ├── phc.py                 # PHC master data endpoints
│   │   ├── inventory.py           # GET/POST medicine inventory
│   │   ├── beds.py                # GET/POST bed management
│   │   ├── doctors.py             # GET/POST doctor attendance
│   │   ├── tests.py               # GET/POST test availability
│   │   ├── footfall.py            # GET/POST patient footfall
│   │   ├── alerts.py              # GET low-stock + redistribution
│   │   ├── dashboard.py           # GET aggregated dashboard cards
│   │   └── generic_update.py      # Unified POST /api/v1/update dispatcher
│   └── services/
│       └── redistribution.py      # Pandas analytics: alerts + redistribution
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 4. Getting Started

### 4.1 Prerequisites
- Python 3.11 or later
- pip

### 4.2 Installation

```bash
cd operations-agent
python -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 4.3 Configure environment

```bash
cp .env.example .env
# Edit .env if you want to change the DB path, port, or business rule
# thresholds (reorder level defaults, redistribution safety buffer, etc.)
```

### 4.4 Run the server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

On first run, the app automatically:
1. Creates the SQLite database file (path from `DATABASE_PATH`, default
   `./phc_operations.db`).
2. Creates all tables and indexes.
3. Seeds 5 sample PHCs with inventory, beds, doctors, tests, and 7 days of
   footfall data (only if the database is empty and `SEED_ON_STARTUP=true`).

### 4.5 Explore the API

- Interactive Swagger docs: **http://localhost:8000/docs**
- ReDoc: **http://localhost:8000/redoc**
- Health check: **http://localhost:8000/health**

---

## 5. REST API Reference

All endpoints are namespaced under `/api/v1`. Full interactive documentation
is available at `/docs`.

### 5.1 PHC Master Data
| Method | Path             | Description |
|--------|------------------|--------------|
| GET    | `/api/v1/phc`    | List all PHCs |
| POST   | `/api/v1/phc`    | Register a new PHC |

### 5.2 Medicine Inventory
| Method | Path                        | Description |
|--------|-----------------------------|--------------|
| GET    | `/api/v1/inventory`         | List inventory (filters: `phc_id`, `medicine_name`, `low_stock_only`) |
| GET    | `/api/v1/inventory/{id}`    | Get a single inventory record |
| POST   | `/api/v1/inventory/update`  | Upsert stock level, unit, reorder level for a PHC + medicine |
| POST   | `/api/v1/inventory/adjust`  | Adjust quantity by a relative delta (dispense/restock) |

### 5.3 Bed Management
| Method | Path                    | Description |
|--------|-------------------------|--------------|
| GET    | `/api/v1/beds`          | List bed status for all PHCs (filter: `phc_id`) |
| GET    | `/api/v1/beds/{phc_id}` | Get bed status for one PHC |
| POST   | `/api/v1/beds/update`   | Upsert total/occupied bed counts |

### 5.4 Doctor Attendance
| Method | Path                        | Description |
|--------|-----------------------------|--------------|
| GET    | `/api/v1/doctors`          | List attendance (filters: `phc_id`, `attendance_date`, `status`) |
| GET    | `/api/v1/doctors/{id}`     | Get a single attendance record |
| POST   | `/api/v1/doctors/update`   | Upsert a doctor's attendance for a date/shift |

### 5.5 Test Availability
| Method | Path                      | Description |
|--------|---------------------------|--------------|
| GET    | `/api/v1/tests`           | List tests (filters: `phc_id`, `test_name`, `available_only`) |
| GET    | `/api/v1/tests/{id}`      | Get a single test record |
| POST   | `/api/v1/tests/update`    | Upsert test availability + turnaround time |

### 5.6 Patient Footfall
| Method | Path                        | Description |
|--------|-----------------------------|--------------|
| GET    | `/api/v1/footfall`         | List footfall (filters: `phc_id`, `visit_date`, `department`) |
| POST   | `/api/v1/footfall/update`  | Upsert (`mode=set`) or increment (`mode=increment`) patient count |

### 5.7 Alerts & Redistribution (Pandas-powered)
| Method | Path                              | Description |
|--------|-----------------------------------|--------------|
| GET    | `/api/v1/alerts/low-stock`        | Medicines at/below reorder level, ranked by severity |
| GET    | `/api/v1/alerts/redistribution`   | Recommended stock transfers between PHCs |

### 5.8 Dashboard
| Method | Path                  | Description |
|--------|-----------------------|--------------|
| GET    | `/api/v1/dashboard`  | Aggregated summary cards + alerts + recommendations, ready for a front-end dashboard |

### 5.9 Unified Update Endpoint
| Method | Path                | Description |
|--------|---------------------|--------------|
| POST   | `/api/v1/update`   | Single dispatch endpoint for any resource — body: `{"resource": "inventory"\|"beds"\|"doctors"\|"tests"\|"footfall", "data": {...}}` |

---

## 6. Example Requests

### Get low stock alerts
```bash
curl http://localhost:8000/api/v1/alerts/low-stock
```

### Get redistribution recommendations
```bash
curl http://localhost:8000/api/v1/alerts/redistribution
```

### Update medicine inventory
```bash
curl -X POST http://localhost:8000/api/v1/inventory/update \
  -H "Content-Type: application/json" \
  -d '{
        "phc_id": 1,
        "medicine_name": "Paracetamol",
        "quantity": 15,
        "unit": "strips",
        "reorder_level": 40
      }'
```

### Adjust inventory after dispensing medicine
```bash
curl -X POST http://localhost:8000/api/v1/inventory/adjust \
  -H "Content-Type: application/json" \
  -d '{"phc_id": 1, "medicine_name": "Paracetamol", "delta": -3}'
```

### Update bed occupancy
```bash
curl -X POST http://localhost:8000/api/v1/beds/update \
  -H "Content-Type: application/json" \
  -d '{"phc_id": 1, "total_beds": 20, "occupied_beds": 18}'
```

### Mark doctor attendance
```bash
curl -X POST http://localhost:8000/api/v1/doctors/update \
  -H "Content-Type: application/json" \
  -d '{
        "phc_id": 1,
        "name": "Dr. Anita Rao",
        "specialization": "General Medicine",
        "status": "present",
        "attendance_date": "2026-07-06",
        "shift": "morning"
      }'
```

### Update test availability
```bash
curl -X POST http://localhost:8000/api/v1/tests/update \
  -H "Content-Type: application/json" \
  -d '{
        "phc_id": 1,
        "test_name": "Blood Sugar",
        "available": true,
        "turnaround_time_hours": 1
      }'
```

### Log patient footfall
```bash
curl -X POST http://localhost:8000/api/v1/footfall/update \
  -H "Content-Type: application/json" \
  -d '{
        "phc_id": 1,
        "visit_date": "2026-07-06",
        "department": "general",
        "patient_count": 5,
        "mode": "increment"
      }'
```

### Unified update endpoint
```bash
curl -X POST http://localhost:8000/api/v1/update \
  -H "Content-Type: application/json" \
  -d '{
        "resource": "beds",
        "data": {"phc_id": 2, "total_beds": 30, "occupied_beds": 25}
      }'
```

### Get dashboard cards
```bash
curl http://localhost:8000/api/v1/dashboard
```

---

## 7. Redistribution Algorithm (Pandas)

Implemented in `app/services/redistribution.py`:

1. Load all `medicine_inventory` rows (joined with PHC district) into a
   Pandas DataFrame.
2. **Low stock detection:** flag rows where `quantity <= reorder_level`;
   classify as `critical` (quantity ≤ 50% of reorder level, or zero) or
   `warning` otherwise; sort by severity then shortfall size.
3. **Redistribution matching:** group by `medicine_name`. For each medicine:
   - Compute each PHC's `deficit` (`reorder_level - quantity`, floor 0) and
     `surplus` (`quantity - reorder_level - safety_buffer`, floor 0). The
     safety buffer (`REDISTRIBUTION_SAFETY_BUFFER` in `.env`) ensures a
     donor PHC never gives away stock it will soon need itself.
   - For each PHC with a deficit (largest deficit first), rank potential
     donor PHCs — **same district first**, then by largest surplus — and
     allocate transfers until the deficit is covered or donors are exhausted.
   - Emit a recommendation per transfer with quantity, source/destination
     PHC, district match flag, and a human-readable note.

---

## 8. Data Model

- **phc** — id, name, code, district, address, contact_number
- **medicine_inventory** — phc_id, medicine_name, quantity, unit, reorder_level
- **beds** — phc_id, total_beds, occupied_beds
- **doctors** — phc_id, name, specialization, status, attendance_date, shift
- **tests** — phc_id, test_name, available, turnaround_time_hours
- **footfall** — phc_id, visit_date, department, patient_count

All tables use `ON DELETE CASCADE` from `phc`, foreign keys enforced via
`PRAGMA foreign_keys = ON`.

---

## 9. Configuration Reference (`.env`)

| Variable                          | Default                  | Description |
|------------------------------------|---------------------------|--------------|
| `APP_NAME`                         | PHC Operations Agent      | Displayed in OpenAPI docs |
| `APP_HOST` / `APP_PORT`            | 0.0.0.0 / 8000            | Bind address for `uvicorn` |
| `APP_ENV`                          | development                | Free-form environment label |
| `LOG_LEVEL`                        | info                        | Python logging level |
| `DATABASE_PATH`                    | ./phc_operations.db        | SQLite file path |
| `SEED_ON_STARTUP`                  | true                        | Auto-seed sample data if DB is empty |
| `DEFAULT_REORDER_LEVEL`            | 20                          | Used when a medicine is added without one |
| `REDISTRIBUTION_SAFETY_BUFFER`     | 10                          | Stock a donor PHC must keep above its own reorder level |
| `CORS_ORIGINS`                     | *                           | Comma-separated allowed origins |

---

## 10. Production Notes

- Swap `SEED_ON_STARTUP=false` in production so real operational data is
  never overwritten.
- SQLite is suitable for a single-instance PHC/district deployment; for
  multi-region horizontal scaling, point `DATABASE_PATH` at a durable volume
  or migrate the `crud.py` layer to a networked RDBMS (the schema is
  standard SQL and translates directly).
- All write endpoints validate input via Pydantic (types, ranges, enums) and
  enforce referential integrity against the `phc` table before writing.
- Run behind a reverse proxy (nginx/Caddy) with TLS termination; restrict
  `CORS_ORIGINS` to your dashboard's real origin(s) in production.
