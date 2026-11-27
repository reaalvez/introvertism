from dataclasses import dataclass

from app.solver.dto import InstanceDTO, PlacementDTO, SolveOutcome


@dataclass(frozen=True, slots=True)
class RepairSpec:
    baseline_placements: tuple[PlacementDTO, ...]
    frozen_meeting_ids: frozenset[int]
    disrupted_meeting_ids: frozenset[int]
    max_moved_events: int | None = None
    initial_radius: int = 1
    max_radius: int = 3


class MinimalChangeRepairEngine:
    """Lexicographic minimal-change repair engine with escalating radius (PRD §7.6, §10.4).

    Distinguishes Forced disruption moves from Ripple changes and never mutates
    the published baseline timetable directly.
    """

    def repair(
        self,
        instance: InstanceDTO,
        spec: RepairSpec,
        *,
        time_limit_seconds: int = 180,
        seed: int = 42,
    ) -> SolveOutcome:
        raise NotImplementedError("Minimal-change repair engine will be implemented in Phase 3.")
