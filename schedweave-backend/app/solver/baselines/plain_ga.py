"""Condition C: Constraint-aware Plain Genetic Algorithm baseline (PRD §2, §16.2)."""

from __future__ import annotations

import random
import time

from app.solver.dto import (
    InstanceDTO,
    ObjectiveComponents,
    PlacementDTO,
    SolveOutcome,
    SolverStatus,
)
from app.solver.quality import ScheduleQualityEvaluator
from app.solver.validator import IndependentScheduleValidator


class PlainGeneticAlgorithmBaseline:
    """Condition C: Constraint-aware plain genetic algorithm baseline (PRD §2, §16.2)."""

    BASELINE_VERSION = "plain-ga-v1.0.0"

    def __init__(
        self,
        *,
        population_size: int = 36,
        max_generations: int = 80,
        mutation_rate: float = 0.18,
        validator: IndependentScheduleValidator | None = None,
        evaluator: ScheduleQualityEvaluator | None = None,
    ) -> None:
        self.population_size = population_size
        self.max_generations = max_generations
        self.mutation_rate = mutation_rate
        self.validator = validator or IndependentScheduleValidator()
        self.evaluator = evaluator or ScheduleQualityEvaluator()

    def solve(
        self,
        instance: InstanceDTO,
        *,
        time_limit_seconds: float = 30.0,
        seed: int = 42,
    ) -> SolveOutcome:
        started = time.perf_counter()
        rng = random.Random(seed)

        # Precompute static eligible domains per meeting
        domains: dict[int, tuple[list[tuple[int, int]], list[int | None], list[int]]] = {}
        for m in instance.meetings:
            dur = max(1, m.duration_slots)
            slots = [
                (d, s)
                for d in instance.teaching_days
                for s in instance.allowed_start_slots
                if s + dur <= instance.slots_per_day + 2
            ]
            rooms: list[int | None] = (
                [None]
                if m.modality == "Online"
                else [
                    r.room_id
                    for r in instance.rooms
                    if r.capacity >= m.expected_size
                    and (m.required_room_type is None or r.room_type == m.required_room_type)
                ]
            )
            fac = [f.faculty_id for f in instance.faculty if m.course_id in f.qualified_course_ids]
            if not slots or not rooms or not fac:
                return SolveOutcome(
                    status=SolverStatus.INFEASIBLE,
                    placements=tuple(),
                    objective=ObjectiveComponents(unassigned_count=len(instance.meetings)),
                    elapsed_seconds=round(time.perf_counter() - started, 4),
                    solver_version=self.BASELINE_VERSION,
                    seed=seed,
                    termination_reason=f"Plain GA domain empty for meeting {m.meeting_id}.",
                )
            domains[m.meeting_id] = (slots, rooms, fac)

        def random_individual() -> tuple[PlacementDTO, ...]:
            genes: list[PlacementDTO] = []
            for m in instance.meetings:
                if m.is_pinned and m.pinned_placement is not None:
                    d, s, r, f = m.pinned_placement
                    genes.append(PlacementDTO(m.meeting_id, d, s, r, f, False))
                    continue
                slots, rooms, fac = domains[m.meeting_id]
                d, s = rng.choice(slots)
                genes.append(PlacementDTO(m.meeting_id, d, s, rng.choice(rooms), rng.choice(fac), False))
            return tuple(genes)

        def fitness(ind: tuple[PlacementDTO, ...]) -> tuple[int, float, ObjectiveComponents]:
            report = self.validator.validate_schedule(instance, ind)
            obj = self.evaluator.evaluate(instance, ind)
            return (report.hard_conflict_count, obj.total_soft_penalty, obj)

        def crossover(a: tuple[PlacementDTO, ...], b: tuple[PlacementDTO, ...]) -> tuple[PlacementDTO, ...]:
            return tuple(a[i] if rng.random() < 0.5 else b[i] for i in range(len(a)))

        def mutate(ind: tuple[PlacementDTO, ...]) -> tuple[PlacementDTO, ...]:
            out = list(ind)
            for idx, m in enumerate(instance.meetings):
                if m.is_pinned or rng.random() > self.mutation_rate:
                    continue
                slots, rooms, fac = domains[m.meeting_id]
                cur = out[idx]
                pick = rng.randint(0, 2)
                if pick == 0:
                    d, s = rng.choice(slots)
                    out[idx] = PlacementDTO(m.meeting_id, d, s, cur.room_id, cur.faculty_id, False)
                elif pick == 1:
                    out[idx] = PlacementDTO(m.meeting_id, cur.day_index, cur.start_slot, rng.choice(rooms), cur.faculty_id, False)
                else:
                    out[idx] = PlacementDTO(m.meeting_id, cur.day_index, cur.start_slot, cur.room_id, rng.choice(fac), False)
            return tuple(out)

        population = [random_individual() for _ in range(self.population_size)]
        scored = [(fitness(ind), ind) for ind in population]
        scored.sort(key=lambda item: (item[0][0], item[0][1]))
        best_score, best_ind = scored[0]

        for _gen in range(self.max_generations):
            if (time.perf_counter() - started) >= max(0.5, float(time_limit_seconds)):
                break

            elite_cnt = max(2, self.population_size // 6)
            next_pop = [ind for _, ind in scored[:elite_cnt]]
            while len(next_pop) < self.population_size:
                p1 = min(rng.sample(scored, k=3), key=lambda x: (x[0][0], x[0][1]))[1]
                p2 = min(rng.sample(scored, k=3), key=lambda x: (x[0][0], x[0][1]))[1]
                child = mutate(crossover(p1, p2))
                next_pop.append(child)

            scored = [(fitness(ind), ind) for ind in next_pop]
            scored.sort(key=lambda item: (item[0][0], item[0][1]))
            if (scored[0][0][0], scored[0][0][1]) < (best_score[0], best_score[1]):
                best_score, best_ind = scored[0]

        elapsed = round(time.perf_counter() - started, 4)
        hard_conflicts, _soft, best_obj = best_score
        status = SolverStatus.FEASIBLE if hard_conflicts == 0 else SolverStatus.UNKNOWN
        return SolveOutcome(
            status=status,
            placements=best_ind,
            objective=best_obj,
            elapsed_seconds=elapsed,
            solver_version=self.BASELINE_VERSION,
            seed=seed,
            termination_reason=(
                f"Plain GA completed ({status.value}, hard_conflicts={hard_conflicts}, "
                f"soft_penalty={best_obj.total_soft_penalty})"
            ),
        )
