from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

SolverAlgorithm = Literal[
    "joint_cpsat_alns",
    "joint_cpsat",
    "joint_cpsat_fixed_lns",
    "phased_cpsat",
    "plain_ga",
    "minimal_change_repair",
    "infeasibility_diagnostic",
]

SolverStatus = Literal[
    "QUEUED",
    "RUNNING",
    "FEASIBLE",
    "OPTIMAL",
    "INFEASIBLE",
    "UNKNOWN",
    "FAILED",
    "CANCELLED",
    "MODEL_INVALID",
]

ScheduleState = Literal["Draft", "InReview", "Approved", "Published", "Superseded"]


class SolverRunCreate(BaseModel):
    term_id: int
    instance_id: int
    algorithm: SolverAlgorithm = "joint_cpsat_alns"
    seed: int = 42
    allocated_time_seconds: int = Field(default=300, ge=5, le=900)
    baseline_version_id: int | None = None
    idempotency_key: str | None = None
    config: dict[str, object] = Field(default_factory=dict)


class ObjectiveBreakdown(BaseModel):
    unassigned_count: int = 0
    relaxable_violations: int = 0
    moved_events: int = 0
    faculty_preference_penalty: float = 0.0
    fairness_penalty: float = 0.0
    gap_penalty: float = 0.0
    room_use_penalty: float = 0.0
    student_load_penalty: float = 0.0
    total_weighted_penalty: float = 0.0


class SolverRunRead(BaseModel):
    id: int
    run_code: str
    term_id: int
    instance_id: int
    algorithm: SolverAlgorithm
    status: SolverStatus
    seed: int
    allocated_time_seconds: int
    solver_version: str
    input_hash: str
    policy_hash: str
    validated_hard_conflicts: int | None = None
    is_independently_validated: bool = False
    objective: ObjectiveBreakdown | None = None
    created_at: datetime


class ScheduleEventRead(BaseModel):
    id: int
    version_id: int
    offering_id: int | None = None
    course_code: str
    title: str
    section: str
    faculty_id: int | None = None
    faculty_name: str | None = None
    room_id: int | None = None
    room_code: str | None = None
    day_index: int | None = None
    start_time: str | None = None
    end_time: str | None = None
    duration_slots: int = 3
    lecture_hours: float | None = None
    lab_hours: float | None = None
    session_index: int = 1
    weekly_count: int = 1
    is_pinned: bool = False
    is_unassigned: bool = False
    color: Literal["blue", "gold", "teal", "violet"] = "blue"


class ScheduleOverrideRequest(BaseModel):
    expected_revision: int = Field(ge=1)
    event_id: int
    day_index: int = Field(ge=0, le=6)
    start_slot: int = Field(ge=0)
    room_id: int | None = None
    faculty_id: int | None = None
    pin_event: bool = False
    reason: str


class WorkflowActionRequest(BaseModel):
    expected_revision: int = Field(ge=1)
    reason: str | None = None


class DisruptionCreate(BaseModel):
    term_id: int
    baseline_version_id: int
    disruption_type: Literal[
        "FacultyUnavailable",
        "RoomClosure",
        "SlotBlocked",
        "SectionChange",
        "ClassCancelled",
        "ManualOverrideFix",
    ]
    affected_resource_ids: list[int] = Field(default_factory=list)
    frozen_event_ids: list[int] = Field(default_factory=list)
    max_moved_events: int | None = Field(default=None, ge=1)
    notes: str | None = None


class RepairRunCreate(BaseModel):
    baseline_version_id: int
    disruption_id: int
    allocated_time_seconds: int = Field(default=180, ge=5, le=900)
    seed: int = 42


class RepairDiffItemRead(BaseModel):
    title: str
    before: str
    after: str
    reason: str
    kind: Literal["Forced", "Ripple", "Added", "Removed"]


class ConflictRuleGroupRead(BaseModel):
    rule_key: str
    human_name: str
    detail: str
    affected_count: int
    evidence_kind: Literal["PROVEN_CORE", "PRECHECK_BOUND", "HEURISTIC_PROBE"]


class CandidateRelaxationRead(BaseModel):
    title: str
    effect: str
    impact: str
    requires_approval: bool = True


class ExperimentCreate(BaseModel):
    term_id: int
    instance_id: int
    name: str
    experiment_code: Literal["E1", "E2", "E3", "E4", "E5", "E6"]
    algorithms: list[SolverAlgorithm]
    seeds: list[int] = Field(default_factory=lambda: list(range(1, 11)))
    time_limit_seconds: int = Field(default=300, ge=10, le=900)
