"""
Basic integration tests for the Communication & Analytics Agent API.

Run with:
    pytest -v
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

settings = get_settings()
client = TestClient(app)
HEADERS = {"X-API-Key": settings.API_KEY}


def test_health_check():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"


def test_dashboard_root_serves_html():
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]


def test_list_districts():
    res = client.get("/api/v1/districts")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert "district" in data[0]


def test_dashboard_json():
    res = client.get("/api/v1/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert "districts" in data
    assert len(data["districts"]) > 0


def test_remind_requires_api_key():
    payload = {
        "patient_name": "Test Patient",
        "phone": "+919876543210",
        "medicine_name": "Paracetamol 500mg",
        "channel": "sms",
    }
    res = client.post("/api/v1/remind", json=payload)  # no API key header
    assert res.status_code == 401


def test_remind_with_valid_key_simulated():
    payload = {
        "patient_name": "Test Patient",
        "phone": "+919876543210",
        "medicine_name": "Paracetamol 500mg",
        "dosage": "1 tablet",
        "channel": "sms",
    }
    res = client.post("/api/v1/remind", json=payload, headers=HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert data["patient_name"] == "Test Patient"
    assert len(data["results"]) >= 1
    assert data["results"][0]["channel"] == "sms"


def test_emergency_workflow():
    payload = {
        "patient_name": "Emergency Patient",
        "phone": "+919876543211",
        "reason": "Severe chest pain",
        "location": "Test Location",
    }
    res = client.post("/api/v1/emergency", json=payload, headers=HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert data["severity"] in ("critical", "high")
    assert len(data["actions_taken"]) >= 1


def test_forecast_demand():
    payload = {"forecast_type": "demand", "days_ahead": 5}
    res = client.post("/api/v1/forecast", json=payload, headers=HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert data["forecast_type"] == "demand"
    assert "medicines" in data["data"]


def test_forecast_patient():
    payload = {"forecast_type": "patient", "days_ahead": 7}
    res = client.post("/api/v1/forecast", json=payload, headers=HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert "forecast" in data["data"]


def test_forecast_hospital_score():
    payload = {"forecast_type": "hospital_score"}
    res = client.post("/api/v1/forecast", json=payload, headers=HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert "hospitals" in data["data"]
    assert data["data"]["hospitals"][0]["composite_score"] >= 0


def test_daily_report():
    payload = {"report_type": "daily", "include_narrative": True}
    res = client.post("/api/v1/report", json=payload, headers=HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert data["report_type"] == "daily"
    assert "statistics" in data["data"]
    assert os.path.exists(data["file_path"])


def test_district_dashboard_report():
    payload = {"report_type": "district_dashboard"}
    res = client.post("/api/v1/report", json=payload, headers=HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert "districts" in data["data"]
