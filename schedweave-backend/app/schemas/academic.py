from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field


class AcademicDayConfig(BaseModel):
    day_index: int = Field(ge=0, le=6)
    day_name: str
    is_teaching_day: bool = True
    start_time: time = time(8, 0)
    end_time: time = time(17, 0)
    breaks: list[dict[str, str]] = Field(default_factory=list)


class TermCreate(BaseModel):
    code: str
    label: str
    semester: str
    timezone: str = "Asia/Manila"
    start_date: date | None = None
    end_date: date | None = None
    slot_granularity_minutes: int = Field(default=30, ge=15, le=120)
    campus_start: str = "08:00"
    campus_end: str = "17:00"
    is_active: bool = False
    academic_days: list[AcademicDayConfig] = Field(default_factory=list)


class TermUpdate(BaseModel):
    label: str | None = None
    semester: str | None = None
    timezone: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    slot_granularity_minutes: int | None = Field(default=None, ge=15, le=120)
    campus_start: str | None = None
    campus_end: str | None = None
    is_active: bool | None = None
    teaching_day_indices: list[int] | None = None


class TermRead(TermCreate):
    id: int
    is_active: bool
    is_archived: bool
    official_version_id: int | None = None
    revision: int
    total_teaching_slots: int = 0


class DepartmentRead(BaseModel):
    id: int
    code: str
    name: str
    college: str


class ProgramCreate(BaseModel):
    department_id: int
    code: str
    name: str
    degree_level: str = "Undergraduate"


class ProgramRead(ProgramCreate):
    id: int
    readiness_status: Literal["Draft", "Review", "Ready"]
    department_name: str = ""
    department_code: str = ""
    offerings_count: int = 0
    sections_count: int = 0


class CourseCreate(BaseModel):
    department_id: int | None = None
    program_id: int | None = None
    code: str
    title: str
    units: float = Field(default=3.0, ge=0.0)
    lecture_hours: float = Field(default=3.0, ge=0.0, le=9.0)
    lab_hours: float = Field(default=0.0, ge=0.0, le=9.0)
    required_room_type: str = "Lecture Room"


class CourseUpdate(BaseModel):
    title: str | None = None
    units: float | None = Field(default=None, ge=0.0)
    lecture_hours: float | None = Field(default=None, ge=0.0, le=9.0)
    lab_hours: float | None = Field(default=None, ge=0.0, le=9.0)
    required_room_type: str | None = None


class CourseRead(CourseCreate):
    id: int
    program_code: str = "All Programs"
    department_code: str = ""


class SectionCreate(BaseModel):
    term_id: int
    program_id: int
    name: str
    year_level: int = Field(ge=1, le=6)
    expected_size: int = Field(default=35, ge=1)
    cohort_tags: list[str] = Field(default_factory=list)


class SectionRead(SectionCreate):
    id: int
    program_code: str = ""
    offerings_count: int = 0
    status_label: str = "Complete"


class MeetingRequirementCreate(BaseModel):
    meeting_kind: Literal["Lecture", "Laboratory", "Combined"] = "Lecture"
    weekly_count: int = Field(default=1, ge=1, le=7)
    duration_minutes: int = Field(default=60, ge=15, le=540)
    modality: Literal["Onsite", "Online", "Hybrid"] = "Onsite"
    required_room_type: str | None = None
    same_faculty_required: bool = True


class OfferingCreate(BaseModel):
    term_id: int
    course_id: int
    section_id: int
    merged_group_key: str | None = None
    modality: Literal["Onsite", "Online", "Hybrid"] = "Onsite"
    is_mandatory: bool = True
    meetings: list[MeetingRequirementCreate] = Field(default_factory=list)


class OfferingUpdate(BaseModel):
    modality: Literal["Onsite", "Online", "Hybrid"] | None = None
    is_mandatory: bool | None = None
    meetings: list[MeetingRequirementCreate] | None = None


class OfferingRead(OfferingCreate):
    id: int
    course_code: str = ""
    section_name: str = ""
