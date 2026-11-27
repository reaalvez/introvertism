"""Lexicographic minimal-change repair engine with escalating radius over OR-Tools CP-SAT (PRD §7.6, §10.4)."""

from __future__ import annotations

from dataclasses import dataclass
import time

from app.solver.dto import (
    InstanceDTO,
    ObjectiveComponents,
    PlacementDTO,
    SolveOutcome,
    SolverStatus,
)
from app.solver.model_builder import JointCPSATModelBuilder
from app.solver.quality import ScheduleQualityEvaluator
from app.solver.validator import IndependentScheduleValidator


@dataclass(frozen=True, slots=True)
class RepairSpec:
    baseline_placements: tuple[PlacementDTO, ...]
    frozen_meeting_ids: frozenset[int]
    disrupted_meeting_ids: frozenset[int]
    max_moved_events: int | None = None
    initial_radius: int = 1
    max_radius: int = 3


@dataclass(frozen=True, slots=True)
class RepairMoveItem:
    meeting_id: int
    before: PlacementDTO
    after: PlacementDTO
    kind: str  # "Forced" | "Ripple"


class MinimalChangeRepairEngine:
    """Lexicographic minimal-change repair engine with escalating radius (PRD §7.6, §10.4).

    Distinguishes Forced disruption moves from Ripple changes and never mutates
    the published baseline timetable directly.
    """

    REPAIR_VERSION = "minimal-change-repair-v1.0.0"

    def __init__(
        self,
        *,
        model_builder: JointCPSATModelBuilder | None = None,
        validator: IndependentScheduleValidator | None = None,
        evaluator: ScheduleQualityEvaluator | None = None,
    ) -> None:
        self.evaluator = evaluator or ScheduleQualityEvaluator()
        self.model_builder = model_builder or JointCPSATModelBuilder(evaluator=self.evaluator)
        self.validator = validator or IndependentScheduleValidator()

    def _neighborhood_for_radius(
        self,
        instance: InstanceDTO,
        spec: RepairSpec,
        radius: int,
    ) -> frozenset[int]:
        """Return meeting_ids allowed to move at the given escalating radius."""
        all_mids = {m.meeting_id for m in instance.meetings}
        pinned_mids = {m.meeting_id for m in instance.meetings if m.is_pinned}
        hard_frozen = (spec.frozen_meeting_ids | pinned_mids) - spec.disrupted_meeting_ids

        if radius <= 1:
            return frozenset(spec.disrupted_meeting_ids)

        if radius == 2:
            # Disrupted meetings + any meeting sharing a room, faculty, or day with a disrupted meeting
            baseline_map = {p.meeting_id: p for p in spec.baseline_placements}
            disrupted_rooms = {
                baseline_map[m].room_id
                for m in spec.disrupted_meeting_ids
                if m in baseline_map and baseline_map[m].room_id is not None
            }
            disrupted_fac = {
                baseline_map[m].faculty_id
                for m in spec.disrupted_meeting_ids
                if m in baseline_map and baseline_map[m].faculty_id is not None
            }
            disrupted_days = {
                baseline_map[m].day_index
                for m in spec.disrupted_meeting_ids
                if m in baseline_map and baseline_map[m].day_index is not None
            }
            neighbors = set(spec.disrupted_meeting_ids)
            for mid in all_mids - hard_frozen:
                bp = baseline_map.get(mid)
                if bp is None:
                    neighbors.add(mid)
                    continue
                if (
                    bp.room_id in disrupted_rooms
                    or bp.faculty_id in disrupted_fac
                    or bp.day_index in disrupted_days
                ):
                    neighbors.add(mid)
            return frozenset(neighbors)

        # Radius >= 3: all non-frozen meetings can ripple if necessary
        return frozenset(all_mids - hard_frozen)

    def repair(
        self,
        instance: InstanceDTO,
        spec: RepairSpec,
        *,
        time_limit_seconds: float = 30.0,
        seed: int = 42,
    ) -> SolveOutcome:
        started = time.perf_counter()
        all_mids = {m.meeting_id for m in instance.meetings}
        radii = list(range(max(1, spec.initial_radius), max(spec.initial_radius, spec.max_radius) + 1))
        per_radius_budget = max(1.0, time_limit_seconds / max(len(radii), 1))

        last_outcome: SolveOutcome | None = None
        for radius in radii:
            movable = self._neighborhood_for_radius(instance, spec, radius)
            frozen_ids = frozenset(all_mids - movable)

            outcome = self.model_builder.solve(
                instance,
                time_limit_seconds=per_radius_budget,
                seed=seed + radius * 17,
                num_workers=1,
                hints=spec.baseline_placements,
                allow_partial=False,
                baseline=spec.baseline_placements,
                frozen_meeting_ids=frozen_ids,
                max_moved_events=spec.max_moved_events,
            )
            last_outcome = outcome

            if outcome.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) and outcome.placements:
                report = self.validator.validate_schedule(instance, outcome.placements)
                if report.is_valid:
                    elapsed = round(time.perf_counter() - started, 4)
                    return SolveOutcome(
                        status=outcome.status,
                        placements=outcome.placements,
                        objective=outcome.objective,
                        elapsed_seconds=elapsed,
                        solver_version=self.REPAIR_VERSION,
                        seed=seed,
                        termination_reason=(
                            f"Minimal-change CP-SAT repair converged at radius {radius} "
                            f"({outcome.objective.moved_events} moved, 0 hard conflicts)"
                        ),
                        best_bound=outcome.best_bound,
                    )

        elapsed = round(time.perf_counter() - started, 4)
        return SolveOutcome(
            status=last_outcome.status if last_outcome else SolverStatus.INFEASIBLE,
            placements=tuple(),
            objective=ObjectiveComponents(unassigned_count=len(spec.disrupted_meeting_ids)),
            elapsed_seconds=elapsed,
            solver_version=self.REPAIR_VERSION,
            seed=seed,
            termination_reason="No conflict-free repair found within movement budget and escalating radius.",
        )

    @staticmethod
    def classify_moves(
        spec: RepairSpec,
        repaired_placements: tuple[PlacementDTO, ...],
    ) -> list[RepairMoveItem]:
        """Partition changed placements into Forced (disrupted) vs Ripple (discretionary)."""
        baseline_map = {p.meeting_id: p for p in spec.baseline_placements}
        moves: list[RepairMoveItem] = []
        for after in repaired_placements:
            before = baseline_map.get(after.meeting_id)
            if before is None:
                continue
            if (
                before.day_index != after.day_index
                or before.start_slot != after.start_slot
                or before.room_id != after.room_id
                or before.faculty_id != after.faculty_id
                or before.is_unassigned != after.is_unassigned
            ):
                kind = "Forced" if after.meeting_id in spec.disrupted_meeting_ids else "Ripple"
                moves.append(
                    RepairMoveItem(
                        meeting_id=after.meeting_id,
                        before=before,
                        after=after,
                        kind=kind,
                    )
                )
        return moves
