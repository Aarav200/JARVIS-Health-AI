"""
Central application configuration.

All settings are loaded from environment variables (or a local .env file).
See .env.example for the full list of supported variables.
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ---------- Application ----------
    APP_NAME: str = "Communication & Analytics Agent"
    APP_ENV: str = "development"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8003
    LOG_LEVEL: str = "INFO"
    API_KEY: str = "change-me-super-secret-api-key"

    # ---------- Twilio ----------
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_SMS_FROM: str = ""
    TWILIO_VOICE_FROM: str = ""
    TWILIO_WHATSAPP_FROM: str = ""
    EMERGENCY_ESCALATION_NUMBERS: str = ""

    # ---------- Gemini ----------
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-1.5-flash"

    # ---------- Analytics ----------
    DATA_DIR: str = "app/data"
    REPORTS_DIR: str = "reports"
    FORECAST_DEFAULT_DAYS: int = 7

    # ---------- Scheduler ----------
    ENABLE_SCHEDULER: bool = True
    DAILY_REPORT_HOUR: int = 6
    WEEKLY_REPORT_WEEKDAY: str = "mon"
    WEEKLY_REPORT_HOUR: int = 7

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def emergency_numbers_list(self) -> List[str]:
        return [n.strip() for n in self.EMERGENCY_ESCALATION_NUMBERS.split(",") if n.strip()]

    @property
    def twilio_configured(self) -> bool:
        return bool(self.TWILIO_ACCOUNT_SID and self.TWILIO_AUTH_TOKEN)

    @property
    def gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY)


@lru_cache
def get_settings() -> Settings:
    return Settings()
