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
    vision_agent_url: str = "http://localhost:8001"
    operations_agent_url: str = "http://localhost:8002"
    communication_agent_url: str = "http://localhost:8003"
    analytics_agent_url: str = "http://localhost:8004"

    # --- Downstream agent execution paths (appended to base URL) ---
    vision_agent_path: str = "/execute"
    operations_agent_path: str = "/execute"
    communication_agent_path: str = "/execute"
    analytics_agent_path: str = "/execute"

    # --- Downstream agent health check paths ---
    vision_agent_health_path: str = "/health"
    operations_agent_health_path: str = "/health"
    communication_agent_health_path: str = "/health"
    analytics_agent_health_path: str = "/health"

    # --- HTTP client behavior ---
    request_timeout_seconds: float = 15.0
    health_check_timeout_seconds: float = 3.0
    max_retries: int = 2
    retry_backoff_seconds: float = 0.5

    # --- Task queue behavior ---
    task_worker_concurrency: int = 4
    max_log_entries: int = 1000
    max_task_history: int = 500

    # --- CORS ---
    cors_allow_origins: str = "*"

    # --- Security (optional shared secret for agent-to-agent calls) ---
    internal_api_key: str = ""

    # --- Camera module streaming (frames pushed FROM the Camera module,
    # displayed on the Manager dashboard's Camera page). The Manager does
    # not talk to the Vision Agent's /analyze endpoint itself - the Camera
    # module calls that directly - it only receives and caches the latest
    # already-analyzed frame for display. ---
    camera_frame_max_bytes: int = 2_000_000  # ~2MB safety cap per pushed frame (base64 JPEG)
    camera_frame_history_size: int = 30       # bounded in-memory history of recent frame metadata

    @property
    def cors_origins_list(self) -> list[str]:
        if self.cors_allow_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
