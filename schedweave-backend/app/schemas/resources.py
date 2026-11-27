from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

PreferenceLevel = Literal["Preferred", "Available", "Avoid", "Unavailable"]


class CourseHoursOverride(BaseModel):
    course_id: int
    lecture_hours: float = Field(ge=0.0, le=9.0)
    lab_hours: float = Field(ge=0.0, le=9.0)


class FacultyCourseHoursUpdate(BaseModel):
    max_consecutive_hours: int | None = Field(default=None, ge=1, le=12)
    overrides: list[CourseHoursOverride] = Field(default_factory=list)


class FacultyCreate(BaseModel):
    department_id: int
    full_name: str
    initials: str = Field(max_length=4)
    employment_status: Literal["FullTime", "PartTime", "Visiting", "OnLeave"] = "FullTime"
    max_units: float = Field(default=18.0, ge=0.0)
    deloading_units: float = Field(default=0.0, ge=0.0)
    specialization: str | None = None
    max_consecutive_hours: int = Field(default=6, ge=1, le=12)


class FacultyRead(FacultyCreate):
    id: int
    department_name: str = ""
    availability_status: Literal["Available", "Limited", "Unavailable"]
    assigned_units: float = 0.0
    availability_percent: int = 100
    qualified_course_ids: list[int] = Field(default_factory=list)
    qualified_course_codes: list[str] = Field(default_factory=list)
    course_hour_overrides: dict[int, dict[str, float]] = Field(default_factory=dict)
    available_slot_keys: list[str] = Field(default_factory=list)
    unavailable_slot_keys: list[str] = Field(default_factory=list)


class SlotPreference(BaseModel):
    day_index: int = Field(ge=0, le=6)
    start_time: str
    level: PreferenceLevel
    rank: int | None = Field(default=None, ge=1)


class FacultyPreferenceUpdate(BaseModel):
    term_id: int | None = None
    slots: list[SlotPreference] = Field(default_factory=list)
    days_off: list[int] = Field(default_factory=list)
    preferred_course_ids: list[int] = Field(default_factory=list)
    comments: str | None = None
    expires_at: datetime | None = None


class FacultyChangeRequestCreate(BaseModel):
    term_id: int | None = None
    request_type: str
    course_code: str | None = None
    target_event_id: int | None = None
    reason: str


class RoomCreate(BaseModel):
    code: str
    room_type: str
    capacity: int = Field(ge=1)
    building: str
    features: list[str] = Field(default_factory=list)
    accessibility: list[str] = Field(default_factory=list)


class RoomRead(RoomCreate):
    id: int
    is_active: bool
    utilization_percent: int = 0
    closure_count: int = 0
    demand_status: str = "Available"


class RoomClosureCreate(BaseModel):
    term_id: int | None = None
    room_id: int | None = None
    reason_kind: Literal["Closure", "Maintenance", "InstitutionalEvent"] = "Closure"
    day_index: int | None = Field(default=None, ge=0, le=6)
    start_time: str | None = None
    end_time: str | None = None
    reason: str


class PolicyRuleSchema(BaseModel):
    rule_key: str
    human_name: str
    severity: Literal["Hard", "Soft"]
    scope: str
    detail: str
    is_relaxable: bool = False
    is_enabled: bool = True
    weight: int | None = Field(default=None, ge=0, le=1000)


class PolicyCreate(BaseModel):
    term_id: int | None = None
    version_tag: str
    description: str | None = None
    preset_name: str = "Balanced Campus Default"
    rules: list[PolicyRuleSchema] = Field(default_factory=list)


class PolicyRead(PolicyCreate):
    id: int
    policy_hash: str
    status: Literal["Draft", "Approved", "Archived"]
    effective_date: str | None = None
    approved_at: str | None = None
    approval_notes: str | None = None
