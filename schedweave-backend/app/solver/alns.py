"""Adaptive Large Neighborhood Search (ALNS) matheuristic over CP-SAT (PRD §7.5, §10.3).

Implements all 6 destroy operators, adaptive roulette-wheel operator weight updates,
exact OR-Tools CP-SAT neighborhood repair, independent hard-constraint validation,
and strictly monotonic global-best incumbent tracking.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
import random
import time

from app.solver.dto import InstanceDTO, PlacementDTO, SolveOutcome, SolverStatus
from app.solver.model_builder import JointCPSATModelBuilder
from app.solver.quality import ScheduleQualityEvaluator
from app.solver.validator import IndependentScheduleValidator


class DestroyOperator(StrEnum):
    """Six destroy operators defined in PRD §10.3."""

    CONFLICT_PRESSURE = "conflict_pressure"
    FACULTY_OVERLOAD = "faculty_overload"
    ROOM_BOTTLENECK = "room_bottleneck"
    TEMPORAL_BLOCK = "temporal_block"
    RANDOM_DIVERSIFICATION = "random_diversification"
    DISRUPTION_ANCHORED = "disruption_anchored"


@dataclass(slots=True)
class ALNSConfig:
    """Reference adaptive controller parameters from PRD §10.3.1."""

    initial_weight: float = 1.0
    weight_floor: float = 0.1
    update_interval_iterations: int = 5
    decay_alpha: float = 0.8
    reward_global_best: int = 5
    reward_improving_current: int = 3
    reward_accepted_non_improving: int = 1
    reward_rejected: int = 0
    initial_destroy_fraction: float = 0.30
    min_destroy_fraction: float = 0.15
    max_destroy_fraction: float = 0.55
    max_iterations: int = 12
    subproblem_time_limit_seconds: float = 2.0
    acceptance_mode: str = "improving_only"
    enabled_operators: tuple[DestroyOperator, ...] = field(
        default_factory=lambda: tuple(DestroyOperator)
    )


CheckpointCallback = Callable[[int, float, str, float, float, int, str], None]
CancelCheckCallback = Callable[[], bool]


class AdaptiveALNSImprover:
    """Adaptive Large Neighborhood Search post-optimization engine (PRD §7.5, §10.3).

    Guarantees a strictly monotonic immutable global-best feasible incumbent.
    """

    ALNS_VERSION = "joint-cpsat-alns-v1.0.0"

    def __init__(
        self,
        config: ALNSConfig | None = None,
        *,
        model_builder: JointCPSATModelBuilder | None = None,
        validator: IndependentScheduleValidator | None = None,
        evaluator: ScheduleQualityEvaluator | None = None,
    ) -> None:
        self.config = config or ALNSConfig()
        self.evaluator = evaluator or ScheduleQualityEvaluator()
        self.model_builder = model_builder or JointCPSATModelBuilder(evaluator=self.evaluator)
        self.validator = validator or IndependentScheduleValidator()

    def _select_operator(
        self,
        rng: random.Random,
        weights: dict[DestroyOperator, float],
    ) -> DestroyOperator:
        ops = list(self.config.enabled_operators)
        total = sum(weights[op] for op in ops)
        if total <= 0:
            return rng.choice(ops)
        pick = rng.uniform(0.0, total)
        running = 0.0
        for op in ops:
            running += weights[op]
            if running >= pick:
                return op
        return ops[-1]

    def _choose_destroy_set(
        self,
        instance: InstanceDTO,
        placements: tuple[PlacementDTO, ...],
        operator: DestroyOperator,
        destroy_count: int,
        rng: random.Random,
    ) -> set[int]:
        movable = [
            m.meeting_id
            for m in instance.meetings
            if not m.is_pinned
        ]
        if not movable:
            return set()
        k = max(1, min(len(movable), destroy_count))
        placement_by_mid = {p.meeting_id: p for p in placements}
        faculty_by_id = {f.faculty_id: f for f in instance.faculty}
        rooms_by_id = {r.room_id: r for r in instance.rooms}

        if operator == DestroyOperator.FACULTY_OVERLOAD:
            fac_counts: dict[int, list[int]] = defaultdict(list)
            for mid in movable:
                p = placement_by_mid.get(mid)
                if p and p.faculty_id is not None:
                    fac_counts[p.faculty_id].append(mid)
            ranked = sorted(fac_counts.items(), key=lambda kv: len(kv[1]), reverse=True)
            chosen: list[int] = []
            for _fid, mids in ranked:
                chosen.extend(mids)
                if len(chosen) >= k:
                    break
            return set(chosen[:k])

        if operator == DestroyOperator.ROOM_BOTTLENECK:
            room_counts: dict[int, list[int]] = defaultdict(list)
            for mid in movable:
                p = placement_by_mid.get(mid)
                if p and p.room_id is not None:
                    room_counts[p.room_id].append(mid)
            ranked = sorted(
                room_counts.items(),
                key=lambda kv: (
                    1 if kv[0] in rooms_by_id and "Lab" in rooms_by_id[kv[0]].room_type else 0,
                    len(kv[1]),
                ),
                reverse=True,
            )
            chosen = []
            for _rid, mids in ranked:
                chosen.extend(mids)
                if len(chosen) >= k:
                    break
            return set(chosen[:k])

        if operator == DestroyOperator.TEMPORAL_BLOCK:
            day_groups: dict[int, list[int]] = defaultdict(list)
            for mid in movable:
                p = placement_by_mid.get(mid)
                if p and p.day_index is not None:
                    day_groups[p.day_index].append(mid)
            if day_groups:
                target_day = rng.choice(list(day_groups.keys()))
                chosen = list(day_groups[target_day])
                if len(chosen) < k:
                    extras = [m for m in movable if m not in chosen]
                    rng.shuffle(extras)
                    chosen.extend(extras[: k - len(chosen)])
                return set(chosen[:k])

        if operator == DestroyOperator.CONFLICT_PRESSURE:
            # Target meetings with highest faculty slot disutility
            scored: list[tuple[int, int]] = []
            for mid in movable:
                p = placement_by_mid.get(mid)
                score = 0
                if p and p.faculty_id in faculty_by_id and p.day_index is not None and p.start_slot is not None:
                    score = faculty_by_id[p.faculty_id].slot_disutilities.get((p.day_index, p.start_slot), 4)
                scored.append((score, mid))
            scored.sort(key=lambda x: (x[0], rng.random()), reverse=True)
            return {mid for _, mid in scored[:k]}

        if operator == DestroyOperator.DISRUPTION_ANCHORED:
            anchor = rng.choice(movable)
            anchor_p = placement_by_mid.get(anchor)
            chosen = [anchor]
            for mid in movable:
                if mid == anchor:
                    continue
                p = placement_by_mid.get(mid)
                if p and anchor_p and (p.day_index == anchor_p.day_index or p.room_id == anchor_p.room_id or p.faculty_id == anchor_p.faculty_id):
                    chosen.append(mid)
            return set(chosen[:k])

        # RANDOM_DIVERSIFICATION
        return set(rng.sample(movable, k))

    def improve(
        self,
        instance: InstanceDTO,
        incumbent: SolveOutcome,
        *,
        remaining_time_seconds: float,
        seed: int = 42,
        on_checkpoint: CheckpointCallback | None = None,
        should_cancel: CancelCheckCallback | None = None,
    ) -> SolveOutcome:
        started = time.perf_counter()
        if incumbent.status not in (SolverStatus.FEASIBLE, SolverStatus.OPTIMAL) or not incumbent.placements:
            return incumbent

        rng = random.Random(seed)
        global_best = incumbent
        current = incumbent

        weights: dict[DestroyOperator, float] = {
            op: self.config.initial_weight for op in self.config.enabled_operators
        }
        scores: dict[DestroyOperator, float] = {op: 0.0 for op in self.config.enabled_operators}
        uses: dict[DestroyOperator, int] = {op: 0 for op in self.config.enabled_operators}

        destroy_frac = self.config.initial_destroy_fraction
        stagnation = 0

        if on_checkpoint:
            on_checkpoint(
                0,
                incumbent.elapsed_seconds,
                "cp_sat_initial",
                incumbent.objective.total_soft_penalty,
                incumbent.objective.total_soft_penalty,
                5,
                f"OR-Tools CP-SAT initial feasible incumbent (penalty {incumbent.objective.total_soft_penalty:.1f})",
            )

        for iteration in range(1, self.config.max_iterations + 1):
            if should_cancel and should_cancel():
                break
            elapsed_alns = time.perf_counter() - started
            if elapsed_alns >= max(0.5, remaining_time_seconds):
                break

            op = self._select_operator(rng, weights)
            destroy_count = max(2, int(round(len(instance.meetings) * destroy_frac)))
            destroyed = self._choose_destroy_set(instance, current.placements, op, destroy_count, rng)
            frozen_ids = frozenset(m.meeting_id for m in instance.meetings if m.meeting_id not in destroyed)

            sub_budget = min(
                self.config.subproblem_time_limit_seconds,
                max(0.5, remaining_time_seconds - elapsed_alns),
            )
            candidate = self.model_builder.solve(
                instance,
                time_limit_seconds=sub_budget,
                seed=seed + iteration * 31,
                num_workers=1,
                hints=current.placements,
                baseline=current.placements,
                frozen_meeting_ids=frozen_ids,
            )

            # Re-evaluate candidate purely against global objective (without repair-move penalty)
            reward = self.config.reward_rejected
            cand_obj_val = current.objective.total_soft_penalty
            message = f"ALNS {op.value} explored {len(destroyed)} meetings · no improvement"

            if candidate.status in (SolverStatus.FEASIBLE, SolverStatus.OPTIMAL) and candidate.placements:
                report = self.validator.validate_schedule(instance, candidate.placements)
                if report.is_valid:
                    pure_obj = self.evaluator.evaluate(instance, candidate.placements)
                    cand_obj_val = pure_obj.total_soft_penalty
                    candidate_clean = SolveOutcome(
                        status=SolverStatus.FEASIBLE,
                        placements=candidate.placements,
                        objective=pure_obj,
                        elapsed_seconds=round(incumbent.elapsed_seconds + (time.perf_counter() - started), 4),
                        solver_version=self.ALNS_VERSION,
                        seed=seed,
                        termination_reason=f"Improved via ALNS ({op.value})",
                        best_bound=global_best.best_bound,
                    )

                    if pure_obj.lexicographic_key() < global_best.objective.lexicographic_key():
                        global_best = candidate_clean
                        current = candidate_clean
                        reward = self.config.reward_global_best
                        stagnation = 0
                        destroy_frac = max(self.config.min_destroy_fraction, destroy_frac * 0.9)
                        message = f"ALNS {op.value} found new global best ({cand_obj_val:.1f}) · reward {reward}"
                    elif pure_obj.lexicographic_key() < current.objective.lexicographic_key():
                        current = candidate_clean
                        reward = self.config.reward_improving_current
                        stagnation = 0
                        message = f"ALNS {op.value} improved current incumbent ({cand_obj_val:.1f}) · reward {reward}"
                    elif self.config.acceptance_mode != "improving_only" and pure_obj.unassigned_count <= current.objective.unassigned_count:
                        current = candidate_clean
                        reward = self.config.reward_accepted_non_improving
                        stagnation += 1
                    else:
                        stagnation += 1
                        if stagnation >= 2:
                            destroy_frac = min(self.config.max_destroy_fraction, destroy_frac * 1.15)

            uses[op] += 1
            scores[op] += reward

            if iteration % self.config.update_interval_iterations == 0:
                for k_op in self.config.enabled_operators:
                    if uses[k_op] > 0:
                        avg_score = scores[k_op] / uses[k_op]
                        updated = (
                            self.config.decay_alpha * weights[k_op]
                            + (1.0 - self.config.decay_alpha) * avg_score
                        )
                        weights[k_op] = max(self.config.weight_floor, updated)
                        scores[k_op] = 0.0
                        uses[k_op] = 0

            if on_checkpoint:
                on_checkpoint(
                    iteration,
                    round(incumbent.elapsed_seconds + (time.perf_counter() - started), 3),
                    op.value,
                    cand_obj_val,
                    global_best.objective.total_soft_penalty,
                    reward,
                    message,
                )

        total_elapsed = round(incumbent.elapsed_seconds + (time.perf_counter() - started), 4)
        return SolveOutcome(
            status=global_best.status,
            placements=global_best.placements,
            objective=global_best.objective,
            elapsed_seconds=total_elapsed,
            solver_version=self.ALNS_VERSION,
            seed=seed,
            termination_reason=(
                f"Joint CP-SAT + Adaptive ALNS completed ({global_best.status.value}, "
                f"penalty {global_best.objective.total_soft_penalty:.1f})"
            ),
            best_bound=global_best.best_bound,
        )
