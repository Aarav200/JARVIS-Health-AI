"""
Per-agent action maps.

Each downstream agent exposes its OWN REST contract - there is no generic
"/execute" endpoint on any of them. To give callers of the Manager a single
unified envelope (`{"action": ..., "payload": ...}`) while still speaking
each agent's real API, we maintain a small lookup table per agent mapping
a short action name to the (HTTP method, path) that actually exists on
that service.

This is ROUTING metadata only - not business logic. Adding a new action
here does not implement anything new; it just tells the Manager where an
already-existing downstream endpoint lives.
"""

from __future__ import annotations

# Operations Agent (port 8002) - REST resources under /api/v1/*
OPERATIONS_ACTIONS: dict[str, tuple[str, str]] = {
    "list_inventory": ("GET", "/api/v1/inventory"),
    "update_inventory": ("POST", "/api/v1/inventory/update"),
    "adjust_inventory": ("POST", "/api/v1/inventory/adjust"),
    "list_beds": ("GET", "/api/v1/beds"),
    "update_beds": ("POST", "/api/v1/beds/update"),
    "list_doctors": ("GET", "/api/v1/doctors"),
    "update_doctor": ("POST", "/api/v1/doctors/update"),
    "list_tests": ("GET", "/api/v1/tests"),
    "update_test": ("POST", "/api/v1/tests/update"),
    "list_footfall": ("GET", "/api/v1/footfall"),
    "update_footfall": ("POST", "/api/v1/footfall/update"),
    "low_stock_alerts": ("GET", "/api/v1/alerts/low-stock"),
    "redistribution": ("GET", "/api/v1/alerts/redistribution"),
    "dashboard": ("GET", "/api/v1/dashboard"),
    "generic_update": ("POST", "/api/v1/update"),
}

# Communication Agent - part of the combined communication-analytics
# service on port 8003. POST endpoints require an X-API-Key header.
COMMUNICATION_ACTIONS: dict[str, tuple[str, str]] = {
    "remind": ("POST", "/api/v1/remind"),
    "remind_voice": ("POST", "/api/v1/remind/voice"),
    "emergency": ("POST", "/api/v1/emergency"),
}

# Analytics Agent - also part of the combined communication-analytics
# service on port 8003. forecast/report require X-API-Key; dashboard and
# districts are open GET endpoints.
ANALYTICS_ACTIONS: dict[str, tuple[str, str]] = {
    "forecast": ("POST", "/api/v1/forecast"),
    "report": ("POST", "/api/v1/report"),
    "dashboard": ("GET", "/api/v1/dashboard"),
    "districts": ("GET", "/api/v1/districts"),
}

# Actions on the combined service that require the X-API-Key header.
COMMUNICATION_AUTHED_ACTIONS = {"remind", "remind_voice", "emergency"}
ANALYTICS_AUTHED_ACTIONS = {"forecast", "report"}
