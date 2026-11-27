from dataclasses import dataclass, field
from enum import StrEnum


class SolverStatus(StrEnum):
    """Exact status semantics mandated by PRD §8.3 and §10.5."""

    OPTIMAL = "OPTIMAL"
    FEASIBLE = "FEASIBLE"
    INFEASIBLE = "INFEASIBLE"
    UNKNOWN = "UNKNOWN"
    MODEL_INVALID = "MODEL_INVALID"


@dataclass(frozen=True, slots=True)
class MeetingRequirementDTO:
    meeting_id: int
    offering_id: int
    course_id: int
    section_ids: tuple[int, ...]
    duration_slots: int
    modality: str
    required_room_type: str | None
    expected_size: int
    is_mandatory: bool = True
    is_pinned: bool = False
    pinned_placement: tuple[int, int, int | None, int | None] | None = None


@dataclass(frozen=True, slots=True)
class FacultyDTO:
    faculty_id: int
    department_id: int
    employment_status: str
    max_units: float
    deloading_units: float
    qualified_course_ids: frozenset[int]
    hard_unavailable_slots: frozenset[tuple[int, int]]
    slot_disutilities: dict[tuple[int, int], int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RoomDTO:
    room_id: int
    room_type: str
    capacity: int
    building: str
    features: frozenset[str]
    blocked_slots: frozenset[tuple[int, int]] = field(default_factory=frozenset)


@dataclass(frozen=True, slots=True)
class InstanceDTO:
    """Canonical validated immutable input snapshot passed into every solver condition."""

    term_id: int
    timezone: str
    input_hash: str
    policy_hash: str
    slot_granularity_minutes: int
    teaching_days: tuple[int, ...]
    slots_per_day: int
    meetings: tuple[MeetingRequirementDTO, ...]
    faculty: tuple[FacultyDTO, ...]
    rooms: tuple[RoomDTO, ...]
    soft_weights: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PlacementDTO:
    meeting_id: int
    day_index: int | None
    start_slot: int | None
    room_id: int | None
    faculty_id: int | None
    is_unassigned: bool = False


@dataclass(frozen=True, slots=True)
class ObjectiveComponents:
    unassigned_count: int = 0
    relaxable_violations: int = 0
    moved_events: int = 0
    faculty_preference_penalty: float = 0.0
    fairness_penalty: float = 0.0
    gap_penalty: float = 0.0
    room_use_penalty: float = 0.0
    student_load_penalty: float = 0.0

    @property
    def total_soft_penalty(self) -> float:
        return (
            self.faculty_preference_penalty
            + self.fairness_penalty
            + self.gap_penalty
            + self.room_use_penalty
            + self.student_load_penalty
        )


@dataclass(frozen=True, slots=True)
class ValidationViolation:
    rule_key: str
    entity_type: str
    entity_id: int | str
    message: str


@dataclass(frozen=True, slots=True)
class ValidationReport:
    is_valid: bool
    hard_conflict_count: int
    violations: tuple[ValidationViolation, ...] = ()


@dataclass(frozen=True, slots=True)
class SolveOutcome:
    status: SolverStatus
    placements: tuple[PlacementDTO, ...]
    objective: ObjectiveComponents
    elapsed_seconds: float
    solver_version: str
    seed: int
    termination_reason: str
    best_bound: float | None = None
