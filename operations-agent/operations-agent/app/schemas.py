"""Pydantic models used for request validation and response serialization."""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


# --------------------------------------------------------------------------
# PHC
# --------------------------------------------------------------------------
class PHCBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    code: str = Field(..., min_length=2, max_length=20)
    district: str = Field(..., min_length=2, max_length=80)
    address: Optional[str] = None
    contact_number: Optional[str] = None


class PHCCreate(PHCBase):
    pass


class PHCOut(PHCBase):
    id: int
    created_at: str


# --------------------------------------------------------------------------
# Medicine Inventory
# --------------------------------------------------------------------------
class InventoryUpdate(BaseModel):
    phc_id: int
    medicine_name: str = Field(..., min_length=2, max_length=120)
    quantity: int = Field(..., ge=0)
    unit: str = Field(default="units", max_length=20)
    reorder_level: Optional[int] = Field(default=None, ge=0)

    @field_validator("medicine_name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        return v.strip().title()


class InventoryAdjust(BaseModel):
    phc_id: int
    medicine_name: str
    delta: int = Field(..., description="Positive to add stock, negative to consume stock")


class InventoryOut(BaseModel):
    id: int
    phc_id: int
    phc_name: str
    medicine_name: str
    quantity: int
    unit: str
    reorder_level: int
    is_low_stock: bool
    last_updated: str


# --------------------------------------------------------------------------
# Beds
# --------------------------------------------------------------------------
class BedsUpdate(BaseModel):
    phc_id: int
    total_beds: int = Field(..., ge=0)
    occupied_beds: int = Field(..., ge=0)

    @field_validator("occupied_beds")
    @classmethod
    def occupied_not_greater(cls, v: int, info):
        total = info.data.get("total_beds")
        if total is not None and v > total:
            raise ValueError("occupied_beds cannot exceed total_beds")
        return v


class BedsOut(BaseModel):
    id: int
    phc_id: int
    phc_name: str
    total_beds: int
    occupied_beds: int
    available_beds: int
    occupancy_rate_percent: float
    last_updated: str


# --------------------------------------------------------------------------
# Doctors
# --------------------------------------------------------------------------
class DoctorStatus(str, Enum):
    present = "present"
    absent = "absent"
    on_leave = "on_leave"


class DoctorShift(str, Enum):
    morning = "morning"
    evening = "evening"
    night = "night"
    full_day = "full_day"


class DoctorUpdate(BaseModel):
    phc_id: int
    name: str = Field(..., min_length=2, max_length=120)
    specialization: str = Field(..., min_length=2, max_length=80)
    status: DoctorStatus = DoctorStatus.present
    attendance_date: date
    shift: DoctorShift = DoctorShift.morning


class DoctorOut(BaseModel):
    id: int
    phc_id: int
    phc_name: str
    name: str
    specialization: str
    status: str
    attendance_date: str
    shift: str
    last_updated: str


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------
class TestUpdate(BaseModel):
    phc_id: int
    test_name: str = Field(..., min_length=2, max_length=120)
    available: bool = True
    turnaround_time_hours: float = Field(default=24, ge=0)

    @field_validator("test_name")
    @classmethod
    def normalize_test_name(cls, v: str) -> str:
        return v.strip().title()


class TestOut(BaseModel):
    id: int
    phc_id: int
    phc_name: str
    test_name: str
    available: bool
    turnaround_time_hours: float
    last_updated: str


# --------------------------------------------------------------------------
# Footfall
# --------------------------------------------------------------------------
class FootfallUpdate(BaseModel):
    phc_id: int
    visit_date: date
    department: str = Field(default="general", max_length=60)
    patient_count: int = Field(..., ge=0)
    mode: str = Field(
        default="set",
        description="'set' overwrites the count, 'increment' adds to the existing count",
    )

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        if v not in ("set", "increment"):
            raise ValueError("mode must be 'set' or 'increment'")
        return v


class FootfallOut(BaseModel):
    id: int
    phc_id: int
    phc_name: str
    visit_date: str
    department: str
    patient_count: int
    last_updated: str


# --------------------------------------------------------------------------
# Alerts / Redistribution
# --------------------------------------------------------------------------
class LowStockAlert(BaseModel):
    phc_id: int
    phc_name: str
    district: str
    medicine_name: str
    quantity: int
    reorder_level: int
    unit: str
    shortfall: int
    severity: str


class RedistributionRecommendation(BaseModel):
    medicine_name: str
    unit: str
    from_phc_id: int
    from_phc_name: str
    from_district: str
    from_available_surplus: int
    to_phc_id: int
    to_phc_name: str
    to_district: str
    to_current_quantity: int
    to_reorder_level: int
    recommended_transfer_qty: int
    same_district: bool
    note: str


# --------------------------------------------------------------------------
# Generic unified update endpoint
# --------------------------------------------------------------------------
class ResourceType(str, Enum):
    inventory = "inventory"
    beds = "beds"
    doctors = "doctors"
    tests = "tests"
    footfall = "footfall"


class GenericUpdateRequest(BaseModel):
    resource: ResourceType
    data: dict


# --------------------------------------------------------------------------
# Dashboard
# --------------------------------------------------------------------------
class DashboardCard(BaseModel):
    title: str
    value: str
    subtitle: Optional[str] = None
    status: str = Field(default="normal", description="normal | warning | critical")


class DashboardResponse(BaseModel):
    generated_at: str
    cards: list[DashboardCard]
    low_stock_alerts: list[LowStockAlert]
    redistribution_recommendations: list[RedistributionRecommendation]


# ==========================================================================
# ADMIN DASHBOARD CRUD API — ADDITIVE ONLY
#
# Everything below this line is new. Nothing above this line was modified.
# These models back the full CRUD endpoints (/doctor, /inventory, /beds,
# /patients, /queue) added for the Manager's new Admin Dashboard. The
# existing resource-specific upsert schemas above (InventoryUpdate,
# BedsUpdate, DoctorUpdate, TestUpdate, FootfallUpdate, etc.) are untouched
# and continue to back the original /api/v1/... endpoints.
# ==========================================================================

class DeleteResponse(BaseModel):
    """Generic response returned by DELETE endpoints."""
    detail: str
    id: int


# --------------------------------------------------------------------------
# Admin CRUD: Doctors
# --------------------------------------------------------------------------
class DoctorCreate(BaseModel):
    phc_id: int
    name: str = Field(..., min_length=2, max_length=120)
    specialization: str = Field(..., min_length=2, max_length=80)
    status: DoctorStatus = DoctorStatus.present
    attendance_date: date
    shift: DoctorShift = DoctorShift.morning


class DoctorPatch(BaseModel):
    """All fields optional — only fields explicitly provided are updated."""
    phc_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    specialization: Optional[str] = Field(default=None, min_length=2, max_length=80)
    status: Optional[DoctorStatus] = None
    attendance_date: Optional[date] = None
    shift: Optional[DoctorShift] = None


# --------------------------------------------------------------------------
# Admin CRUD: Medicine Inventory
# --------------------------------------------------------------------------
class InventoryCreate(BaseModel):
    phc_id: int
    medicine_name: str = Field(..., min_length=2, max_length=120)
    quantity: int = Field(..., ge=0)
    unit: str = Field(default="units", max_length=20)
    reorder_level: Optional[int] = Field(default=None, ge=0)

    @field_validator("medicine_name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        return v.strip().title()


class InventoryPatch(BaseModel):
    phc_id: Optional[int] = None
    medicine_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    quantity: Optional[int] = Field(default=None, ge=0)
    unit: Optional[str] = Field(default=None, max_length=20)
    reorder_level: Optional[int] = Field(default=None, ge=0)

    @field_validator("medicine_name")
    @classmethod
    def normalize_patch_name(cls, v: Optional[str]) -> Optional[str]:
        return v.strip().title() if v else v


# --------------------------------------------------------------------------
# Admin CRUD: Beds
# --------------------------------------------------------------------------
class BedsCreate(BaseModel):
    phc_id: int
    total_beds: int = Field(..., ge=0)
    occupied_beds: int = Field(..., ge=0)

    @field_validator("occupied_beds")
    @classmethod
    def occupied_not_greater(cls, v: int, info):
        total = info.data.get("total_beds")
        if total is not None and v > total:
            raise ValueError("occupied_beds cannot exceed total_beds")
        return v


class BedsPatch(BaseModel):
    phc_id: Optional[int] = None
    total_beds: Optional[int] = Field(default=None, ge=0)
    occupied_beds: Optional[int] = Field(default=None, ge=0)


# --------------------------------------------------------------------------
# Admin CRUD: Patients
# --------------------------------------------------------------------------
class PatientGender(str, Enum):
    male = "male"
    female = "female"
    other = "other"


class PatientStatus(str, Enum):
    admitted = "admitted"
    discharged = "discharged"
    outpatient = "outpatient"


class PatientCreate(BaseModel):
    phc_id: int
    name: str = Field(..., min_length=2, max_length=120)
    age: Optional[int] = Field(default=None, ge=0, le=150)
    gender: PatientGender = PatientGender.other
    contact_number: Optional[str] = Field(default=None, max_length=20)
    address: Optional[str] = None
    diagnosis: Optional[str] = None
    status: PatientStatus = PatientStatus.outpatient
    admission_date: Optional[date] = None


class PatientPatch(BaseModel):
    phc_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    age: Optional[int] = Field(default=None, ge=0, le=150)
    gender: Optional[PatientGender] = None
    contact_number: Optional[str] = Field(default=None, max_length=20)
    address: Optional[str] = None
    diagnosis: Optional[str] = None
    status: Optional[PatientStatus] = None
    admission_date: Optional[date] = None


class PatientOut(BaseModel):
    id: int
    phc_id: int
    phc_name: str
    name: str
    age: Optional[int] = None
    gender: str
    contact_number: Optional[str] = None
    address: Optional[str] = None
    diagnosis: Optional[str] = None
    status: str
    admission_date: Optional[str] = None
    created_at: str
    last_updated: str


# --------------------------------------------------------------------------
# Admin CRUD: Queue
# --------------------------------------------------------------------------
class QueueStatus(str, Enum):
    waiting = "waiting"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class QueuePriority(str, Enum):
    normal = "normal"
    urgent = "urgent"
    emergency = "emergency"


class QueueCreate(BaseModel):
    phc_id: int
    patient_id: Optional[int] = None
    patient_name: str = Field(..., min_length=1, max_length=120)
    doctor_id: Optional[int] = None
    queue_number: Optional[int] = Field(
        default=None,
        ge=1,
        description="If omitted, the next available queue number for the PHC is assigned automatically",
    )
    status: QueueStatus = QueueStatus.waiting
    priority: QueuePriority = QueuePriority.normal


class QueuePatch(BaseModel):
    phc_id: Optional[int] = None
    patient_id: Optional[int] = None
    patient_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    doctor_id: Optional[int] = None
    queue_number: Optional[int] = Field(default=None, ge=1)
    status: Optional[QueueStatus] = None
    priority: Optional[QueuePriority] = None


class QueueOut(BaseModel):
    id: int
    phc_id: int
    phc_name: str
    patient_id: Optional[int] = None
    patient_name: str
    doctor_id: Optional[int] = None
    doctor_name: Optional[str] = None
    queue_number: int
    status: str
    priority: str
    created_at: str
    last_updated: str
