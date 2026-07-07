"""
Pydantic request/response models shared across the API.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


# ------------------------------------------------------------------ #
# Enums
# ------------------------------------------------------------------ #
class Channel(str, Enum):
    sms = "sms"
    whatsapp = "whatsapp"
    voice = "voice"
    auto = "auto"          # try whatsapp -> sms fallback


class ForecastType(str, Enum):
    demand = "demand"
    medicine = "medicine"
    patient = "patient"
    hospital_score = "hospital_score"
    all = "all"


class ReportType(str, Enum):
    daily = "daily"
    weekly = "weekly"
    district_dashboard = "district_dashboard"


# ------------------------------------------------------------------ #
# /remind
# ------------------------------------------------------------------ #
class ReminderRequest(BaseModel):
    patient_name: str = Field(..., examples=["Ramesh Kumar"])
    phone: str = Field(..., examples=["+919876543210"])
    medicine_name: str = Field(..., examples=["Metformin 500mg"])
    dosage: str = Field(default="1 tablet", examples=["1 tablet"])
    scheduled_time: str = Field(default="", examples=["08:00 AM"])
    channel: Channel = Channel.auto
    language: str = Field(default="en", examples=["en", "hi", "kn"])
    district: Optional[str] = Field(default=None, examples=["Bengaluru Urban"])

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        if not v.startswith("+"):
            raise ValueError("phone must be in E.164 format, e.g. +919876543210")
        return v


class ReminderResult(BaseModel):
    channel: str
    status: str
    detail: str
    sid: Optional[str] = None


class ReminderResponse(BaseModel):
    patient_name: str
    message: str
    results: List[ReminderResult]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ------------------------------------------------------------------ #
# /emergency
# ------------------------------------------------------------------ #
class EmergencyRequest(BaseModel):
    patient_name: str
    phone: str
    reason: str = Field(..., examples=["Severe chest pain, needs ambulance"])
    location: Optional[str] = Field(default=None, examples=["12 MG Road, Bengaluru"])
    district: Optional[str] = Field(default=None, examples=["Bengaluru Urban"])
    additional_contacts: List[str] = Field(default_factory=list)
    escalate_call: bool = True

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        if not v.startswith("+"):
            raise ValueError("phone must be in E.164 format, e.g. +919876543210")
        return v


class EmergencyResponse(BaseModel):
    patient_name: str
    severity: str
    message: str
    actions_taken: List[ReminderResult]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ------------------------------------------------------------------ #
# /forecast
# ------------------------------------------------------------------ #
class ForecastRequest(BaseModel):
    forecast_type: ForecastType = ForecastType.all
    district: Optional[str] = Field(default=None, examples=["Bengaluru Urban"])
    days_ahead: int = Field(default=7, ge=1, le=90)
    medicine_name: Optional[str] = None


class ForecastResponse(BaseModel):
    forecast_type: str
    district: Optional[str]
    days_ahead: int
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    data: dict


# ------------------------------------------------------------------ #
# /report
# ------------------------------------------------------------------ #
class ReportRequest(BaseModel):
    report_type: ReportType = ReportType.daily
    district: Optional[str] = Field(default=None, examples=["Bengaluru Urban"])
    include_narrative: bool = True


class ReportResponse(BaseModel):
    report_type: str
    district: Optional[str]
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    file_path: str
    data: dict
