"""
Async REST clients used by the Manager Agent to call downstream agents.

This module performs NO business logic. It only knows how to:
  - send an HTTP request to an agent's real REST endpoint
  - retry on transient failure
  - measure latency
  - normalize the result into an AgentResponse

The actual work (vision inference, operations scheduling, communication
dispatch, analytics computation) happens inside each independently
running agent service, not here.

IMPORTANT: none of the four downstream agents expose a generic "/execute"
endpoint. Each has its own real REST contract:
  - Vision:        POST /analyze          (multipart camera frame upload)
  - Operations:    GET/POST /api/v1/...   (see app/action_maps.py)
  - Communication: POST /api/v1/remind | /remind/voice | /emergency
  - Analytics:     POST /api/v1/forecast | /report, GET /dashboard | /districts

Communication + Analytics are two logical agents served by ONE physical
service (same base URL), guarded by an X-API-Key header on state-changing
endpoints.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Optional

import httpx

from app.action_maps import (
    ANALYTICS_ACTIONS,
    ANALYTICS_AUTHED_ACTIONS,
    COMMUNICATION_ACTIONS,
    COMMUNICATION_AUTHED_ACTIONS,
    OPERATIONS_ACTIONS,
)
from app.config import get_settings
from app.models import AgentName, AgentResponse

settings = get_settings()

_AGENT_BASE_URLS: dict[AgentName, str] = {
    AgentName.VISION: settings.vision_agent_url,
    AgentName.OPERATIONS: settings.operations_agent_url,
    AgentName.COMMUNICATION: settings.communication_agent_url,
    AgentName.ANALYTICS: settings.analytics_agent_url,
}

_AGENT_HEALTH_PATHS: dict[AgentName, str] = {
    AgentName.VISION: settings.vision_agent_health_path,
    AgentName.OPERATIONS: settings.operations_agent_health_path,
    AgentName.COMMUNICATION: settings.communication_agent_health_path,
    AgentName.ANALYTICS: settings.analytics_agent_health_path,
}

_ACTION_MAPS: dict[AgentName, dict[str, tuple[str, str]]] = {
    AgentName.OPERATIONS: OPERATIONS_ACTIONS,
    AgentName.COMMUNICATION: COMMUNICATION_ACTIONS,
    AgentName.ANALYTICS: ANALYTICS_ACTIONS,
}

_AUTHED_ACTIONS: dict[AgentName, set[str]] = {
    AgentName.COMMUNICATION: COMMUNICATION_AUTHED_ACTIONS,
    AgentName.ANALYTICS: ANALYTICS_AUTHED_ACTIONS,
}


class UnknownActionError(ValueError):
    """Raised when a caller asks for an action that doesn't exist on an agent."""


def resolve_action(agent: AgentName, action: str) -> tuple[str, str]:
    """Look up the (method, path) for a given agent + action name."""
    action_map = _ACTION_MAPS.get(agent, {})
    if action not in action_map:
        valid = ", ".join(sorted(action_map)) or "(no actions defined)"
        raise UnknownActionError(f"Unknown action '{action}' for {agent.value} agent. Valid actions: {valid}")
    return action_map[action]


def _json_headers(agent: AgentName, action: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if action in _AUTHED_ACTIONS.get(agent, set()):
        headers["X-API-Key"] = settings.communication_api_key
    if settings.internal_api_key:
        headers["X-Internal-Api-Key"] = settings.internal_api_key
    return headers


async def _request_with_retry(
    method: str,
    url: str,
    *,
    json_body: Optional[dict[str, Any]] = None,
    params: Optional[dict[str, Any]] = None,
    headers: Optional[dict[str, str]] = None,
    files: Optional[dict[str, Any]] = None,
) -> tuple[Optional[httpx.Response], Optional[str], float]:
    """Shared retry/backoff core used by every downstream call.

    Returns (response_or_none, last_error_or_none, total_latency_ms).
    """
    last_error: Optional[str] = None
    attempts = settings.max_retries + 1
    start = time.perf_counter()

    for attempt in range(1, attempts + 1):
        try:
            async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
                resp = await client.request(
                    method, url, json=json_body, params=params, headers=headers, files=files
                )
            if 200 <= resp.status_code < 300:
                latency_ms = (time.perf_counter() - start) * 1000
                return resp, None, round(latency_ms, 2)
            last_error = f"Agent responded with status {resp.status_code}: {resp.text[:300]}"

        except httpx.TimeoutException:
            last_error = f"Timed out after {settings.request_timeout_seconds}s calling {url}"
        except httpx.ConnectError:
            last_error = f"Could not connect to {url}"
        except httpx.HTTPError as exc:
            last_error = f"HTTP error calling {url}: {exc}"

        if attempt < attempts:
            await asyncio.sleep(settings.retry_backoff_seconds * attempt)

    latency_ms = (time.perf_counter() - start) * 1000
    return None, last_error, round(latency_ms, 2)


async def call_agent_action(
    agent: AgentName,
    request_id: str,
    action: str,
    payload: dict[str, Any],
) -> AgentResponse:
    """Call a named action on the Operations, Communication, or Analytics
    agent, using each agent's real REST contract. Retries transient network
    errors up to settings.max_retries times. Never raises - always returns
    an AgentResponse, with success=False and an error message on failure.
    """
    try:
        method, path = resolve_action(agent, action)
    except UnknownActionError as exc:
        return AgentResponse(agent=agent, request_id=request_id, success=False, error=str(exc))

    base_url = _AGENT_BASE_URLS[agent]
    url = f"{base_url.rstrip('/')}{path}"
    headers = _json_headers(agent, action)

    json_body = payload if method == "POST" else None
    params = payload if method == "GET" else None

    resp, error, latency_ms = await _request_with_retry(
        method, url, json_body=json_body, params=params, headers=headers
    )

    if resp is not None:
        try:
            data = resp.json()
        except ValueError:
            data = {"raw": resp.text}
        return AgentResponse(
            agent=agent, request_id=request_id, success=True,
            status_code=resp.status_code, data=data, latency_ms=latency_ms,
        )

    return AgentResponse(agent=agent, request_id=request_id, success=False, error=error, latency_ms=latency_ms)


async def call_vision_analyze(
    request_id: str,
    frame_bytes: bytes,
    filename: str = "frame.jpg",
    content_type: str = "image/jpeg",
) -> AgentResponse:
    """Send a camera frame to the Vision Agent's POST /analyze (multipart)."""

    base_url = _AGENT_BASE_URLS[AgentName.VISION]
    url = f"{base_url.rstrip('/')}{settings.vision_analyze_path}"

    headers = {}
    if settings.vision_api_key:
        headers["X-Api-Key"] = settings.vision_api_key

    files = {"frame": (filename, frame_bytes, content_type)}

    resp, error, latency_ms = await _request_with_retry("POST", url, headers=headers, files=files)

    if resp is not None:
        try:
            data = resp.json()
        except ValueError:
            data = {"raw": resp.text}
        return AgentResponse(
            agent=AgentName.VISION, request_id=request_id, success=True,
            status_code=resp.status_code, data=data, latency_ms=latency_ms,
        )

    return AgentResponse(agent=AgentName.VISION, request_id=request_id, success=False, error=error, latency_ms=latency_ms)


async def check_agent_health(agent: AgentName) -> tuple[bool, Optional[float], Optional[str]]:
    """Ping a downstream agent's health endpoint.

    Returns (is_healthy, latency_ms, detail_message).
    """

    base_url = _AGENT_BASE_URLS[agent]
    path = _AGENT_HEALTH_PATHS[agent]
    url = f"{base_url.rstrip('/')}{path}"

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=settings.health_check_timeout_seconds) as client:
            resp = await client.get(url)
        latency_ms = (time.perf_counter() - start) * 1000

        if 200 <= resp.status_code < 300:
            return True, round(latency_ms, 2), "OK"
        return False, round(latency_ms, 2), f"Unhealthy status code {resp.status_code}"

    except httpx.TimeoutException:
        return False, None, "Health check timed out"
    except httpx.ConnectError:
        return False, None, "Connection refused / agent unreachable"
    except httpx.HTTPError as exc:
        return False, None, f"Health check error: {exc}"
