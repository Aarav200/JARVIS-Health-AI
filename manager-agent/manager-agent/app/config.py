"""
Centralized configuration for the Manager Agent.

All downstream agent locations and manager behavior knobs are sourced
from environment variables (see .env.example). The Manager Agent never
hardcodes business logic or endpoint behavior of the downstream agents -
it only needs to know WHERE they are and HOW LONG to wait for them.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Manager Agent identity ---
    app_name: str = "JARVIS Health AI - Manager Agent"
    environment: str = "development"
    manager_host: str = "0.0.0.0"
    manager_port: int = 8000

    # --- Downstream agent base URLs (each agent runs independently) ---
    # NOTE: Communication and Analytics are two logical agents served by the
    # SAME physical service (the "communication-analytics-agent"), so they
    # share a base URL by default. Vision and Operations are separate
    # physical services.
    vision_agent_url: str = "http://localhost:8001"
    operations_agent_url: str = "http://localhost:8002"
    communication_agent_url: str = "http://localhost:8003"
    analytics_agent_url: str = "http://localhost:8003"

    # --- Downstream agent health check paths ---
    # All four agents expose a liveness probe at GET /health.
    vision_agent_health_path: str = "/health"
    operations_agent_health_path: str = "/health"
    communication_agent_health_path: str = "/health"
    analytics_agent_health_path: str = "/health"

    # --- Vision Agent: single multipart endpoint, takes a camera frame. ---
    vision_analyze_path: str = "/analyze"

    # --- HTTP client behavior ---
    request_timeout_seconds: float = 15.0
    health_check_timeout_seconds: float = 3.0
    max_retries: int = 2
    retry_backoff_seconds: float = 0.5

    # --- Continuous health monitoring (heartbeat) ---
    heartbeat_interval_seconds: float = 15.0

    # --- Task queue behavior ---
    task_worker_concurrency: int = 4
    max_log_entries: int = 1000
    max_task_history: int = 500
    max_workflow_history: int = 200

    # --- CORS ---
    cors_allow_origins: str = "*"

    # --- Security (per-downstream-agent shared secrets) ---
    internal_api_key: str = ""
    # The Communication & Analytics agent guards its POST endpoints with an
    # X-API-Key header (see its own API_KEY setting) - must match.
    communication_api_key: str = "change-me-super-secret-api-key"
    # Vision agent auth is optional/disabled unless VISION_AGENT_API_KEY is
    # set on that service. Leave blank here to match the default (no auth).
    vision_api_key: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        if self.cors_allow_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

heartbeat_interval_seconds: float = 15.0

max_workflow_history: int = 200

communication_api_key: str = "change-me-super-secret-api-key"

vision_api_key: str = ""