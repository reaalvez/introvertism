"""Condition B: Sequential Phased CP-SAT baseline (Phase 1: time+room, Phase 2: faculty) (PRD §2, §16.2)."""

from __future__ import annotations

from collections import defaultdict
import time
from typing import Any

from ortools.sat.python import cp_model

from app.solver.dto import (
    InstanceDTO,
    ObjectiveComponents,
    PlacementDTO,
    SolveOutcome,
    SolverStatus,
    resolve_meeting_hours_and_slots,
)
from app.solver.quality import ScheduleQualityEvaluator


def _slot_range_blocked(day: int, start: int, dur: int, blocked: frozenset[tuple[int, int]]) -> bool:
    return any((day, s) in blocked for s in range(start, start + dur))


class PhasedCPSATBaseline:
    """Condition B: Sequential phased CP-SAT (time/room first, faculty second) (PRD §2, §16.2)."""

    BASELINE_VERSION = "phased-cpsat-v1.0.0"

    def __init__(self, evaluator: ScheduleQualityEvaluator | None = None) -> None:
        self.evaluator = evaluator or ScheduleQualityEvaluator()

    def solve(
        self,
        instance: InstanceDTO,
        *,
        time_limit_seconds: float = 60.0,
        seed: int = 42,
    ) -> SolveOutcome:
        started = time.perf_counter()
        half_budget = max(1.0, float(time_limit_seconds) * 0.5)
        rooms_by_id = {r.room_id: r for r in instance.rooms}

        # ------------------------------------------------------------------
        # Phase 1: Decide (day, start_slot, room) ignoring faculty conflicts
        # ------------------------------------------------------------------
        m1 = cp_model.CpModel()
        time_vars: dict[tuple[int, int, int], cp_model.IntVar] = {}
        room_vars: dict[tuple[int, int | None], cp_model.IntVar] = {}
        room_day_ivs: dict[tuple[int, int], list[cp_model.IntervalVar]] = defaultdict(list)
        sec_day_ivs: dict[tuple[int, int], list[cp_model.IntervalVar]] = defaultdict(list)
        obj1: list[Any] = []

        for meeting in instance.meetings:
            mid = meeting.meeting_id
            # Reserve the longest duration among qualified faculty so Phase 2 never overflows Phase 1's room/section window
            qual_durs = [
                resolve_meeting_hours_and_slots(meeting, f, instance.slot_granularity_minutes)[2]
                for f in instance.faculty
                if meeting.course_id in f.qualified_course_ids
            ]
            dur = max(1, max(qual_durs) if qual_durs else meeting.duration_slots)
            cand_slots = [
                (d, s)
                for d in instance.teaching_days
                for s in instance.allowed_start_slots
                if s + dur <= instance.slots_per_day
            ]
            elig_rooms: list[int | None] = (
                [None]
                if meeting.modality == "Online"
                else [
                    r.room_id
                    for r in instance.rooms
                    if r.capacity >= meeting.expected_size
                    and (meeting.required_room_type is None or r.room_type == meeting.required_room_type)
                ]
            )
            if not cand_slots or not elig_rooms:
                return SolveOutcome(
                    status=SolverStatus.INFEASIBLE,
                    placements=tuple(),
                    objective=ObjectiveComponents(unassigned_count=len(instance.meetings)),
                    elapsed_seconds=round(time.perf_counter() - started, 4),
                    solver_version=self.BASELINE_VERSION,
                    seed=seed,
                    termination_reason="Phase 1 (time/room) domain empty.",
                )

            m_tvs: list[cp_model.IntVar] = []
            for d, s in cand_slots:
                tv = m1.NewBoolVar(f"p1t_m{mid}_{d}_{s}")
                time_vars[(mid, d, s)] = tv
                m_tvs.append(tv)
                for sec_id in meeting.section_ids:
                    iv = m1.NewOptionalFixedSizeIntervalVar(s, dur, tv, f"p1s_{mid}_{sec_id}_{d}_{s}")
                    sec_day_ivs[(sec_id, d)].append(iv)

            m_rvs: list[cp_model.IntVar] = []
            for rid in elig_rooms:
                rv = m1.NewBoolVar(f"p1r_m{mid}_{rid}")
                room_vars[(mid, rid)] = rv
                m_rvs.append(rv)
                if rid is not None:
                    room = rooms_by_id[rid]
                    excess = max(0, room.capacity - meeting.expected_size)
                    if excess > 0:
                        obj1.append(excess * rv)
                    for d, s in cand_slots:
                        tv = time_vars[(mid, d, s)]
                        if _slot_range_blocked(d, s, dur, room.blocked_slots):
                            m1.Add(tv + rv <= 1)
                        else:
                            act = m1.NewBoolVar(f"p1tr_{mid}_{rid}_{d}_{s}")
                            m1.AddBoolAnd([tv, rv]).OnlyEnforceIf(act)
                            m1.AddBoolOr([tv.Not(), rv.Not()]).OnlyEnforceIf(act.Not())
                            iv = m1.NewOptionalFixedSizeIntervalVar(s, dur, act, f"p1rm_{mid}_{rid}_{d}_{s}")
                            room_day_ivs[(rid, d)].append(iv)

            m1.AddExactlyOne(m_tvs)
            m1.AddExactlyOne(m_rvs)

        for ivs in room_day_ivs.values():
            if len(ivs) > 1:
                m1.AddNoOverlap(ivs)
        for ivs in sec_day_ivs.values():
            if len(ivs) > 1:
                m1.AddNoOverlap(ivs)

        # H09 Phase 1: split sessions of same offering on distinct days
        off_groups: dict[int, list[int]] = defaultdict(list)
        for m in instance.meetings:
            off_groups[m.offering_id].append(m.meeting_id)
        for mids in off_groups.values():
            if len(mids) > 1 and len(instance.teaching_days) >= len(mids):
                for d in instance.teaching_days:
                    day_tvs = [
                        tv
                        for (k_mid, k_d, _s), tv in time_vars.items()
                        if k_mid in mids and k_d == d
                    ]
                    if len(day_tvs) > 1:
                        m1.AddAtMostOne(day_tvs)
        if obj1:
            m1.Minimize(sum(obj1))

        s1 = cp_model.CpSolver()
        s1.parameters.max_time_in_seconds = half_budget
        s1.parameters.random_seed = abs(int(seed)) % 2_147_483_647
        s1.parameters.num_search_workers = 1
        st1 = s1.Solve(m1)
        if st1 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return SolveOutcome(
                status=SolverStatus.INFEASIBLE if st1 == cp_model.INFEASIBLE else SolverStatus.UNKNOWN,
                placements=tuple(),
                objective=ObjectiveComponents(unassigned_count=len(instance.meetings)),
                elapsed_seconds=round(time.perf_counter() - started, 4),
                solver_version=self.BASELINE_VERSION,
                seed=seed,
                termination_reason="Phase 1 (time/room) failed to find feasible layout.",
            )

        fixed_time_room: dict[int, tuple[int, int, int | None]] = {}
        for meeting in instance.meetings:
            mid = meeting.meeting_id
            chosen_d, chosen_s = 0, 0
            for (k_mid, d, s), tv in time_vars.items():
                if k_mid == mid and s1.Value(tv) == 1:
                    chosen_d, chosen_s = d, s
                    break
            chosen_r: int | None = None
            for (k_mid, rid), rv in room_vars.items():
                if k_mid == mid and s1.Value(rv) == 1:
                    chosen_r = rid
                    break
            fixed_time_room[mid] = (chosen_d, chosen_s, chosen_r)

        # ------------------------------------------------------------------
        # Phase 2: Assign qualified faculty onto fixed (day, start, room)
        # ------------------------------------------------------------------
        m2 = cp_model.CpModel()
        fac_vars: dict[tuple[int, int], cp_model.IntVar] = {}
        unassigned_vars: dict[int, cp_model.IntVar] = {}
        fac_day_ivs: dict[tuple[int, int], list[cp_model.IntervalVar]] = defaultdict(list)
        fac_load_terms: dict[int, list[Any]] = defaultdict(list)
        obj2: list[Any] = []
        w_pref = max(1, int(round(instance.soft_weights.get("S02", 75) / 10)))

        for meeting in instance.meetings:
            mid = meeting.meeting_id
            d, s, _rid = fixed_time_room[mid]
            u_var = m2.NewBoolVar(f"p2u_m{mid}")
            unassigned_vars[mid] = u_var
            obj2.append(1_000_000 * u_var)

            elig_f: list[cp_model.IntVar] = []
            units_scaled = max(1, int(round(meeting.units * 10)))
            for fac in instance.faculty:
                if meeting.course_id not in fac.qualified_course_ids:
                    continue
                _lh, _labh, dur = resolve_meeting_hours_and_slots(meeting, fac, instance.slot_granularity_minutes)
                if dur > max(2, fac.max_consecutive_hours * 2) or s + dur > instance.slots_per_day:
                    continue
                if _slot_range_blocked(d, s, dur, fac.hard_unavailable_slots):
                    continue
                fv = m2.NewBoolVar(f"p2f_m{mid}_f{fac.faculty_id}")
                fac_vars[(mid, fac.faculty_id)] = fv
                elig_f.append(fv)
                fac_load_terms[fac.faculty_id].append(units_scaled * fv)
                iv = m2.NewOptionalFixedSizeIntervalVar(s, dur, fv, f"p2fiv_{mid}_{fac.faculty_id}_{d}")
                fac_day_ivs[(fac.faculty_id, d)].append(iv)
                disutil = fac.slot_disutilities.get((d, s), 4)
                if disutil > 0:
                    obj2.append(disutil * w_pref * fv)

            m2.AddExactlyOne(elig_f + [u_var])

        for ivs in fac_day_ivs.values():
            if len(ivs) > 1:
                m2.AddNoOverlap(ivs)
        for mids in off_groups.values():
            if len(mids) > 1:
                anchor_id = mids[0]
                for peer_id in mids[1:]:
                    for fac in instance.faculty:
                        a_v = fac_vars.get((anchor_id, fac.faculty_id))
                        p_v = fac_vars.get((peer_id, fac.faculty_id))
                        if a_v is not None and p_v is not None:
                            m2.Add(a_v == p_v)
                        elif a_v is not None:
                            m2.Add(a_v == 0)
                        elif p_v is not None:
                            m2.Add(p_v == 0)
        for fac in instance.faculty:
            terms = fac_load_terms.get(fac.faculty_id, [])
            if terms:
                cap_scaled = max(0, int(round(max(0.0, fac.max_units - fac.deloading_units) * 10)))
                m2.Add(sum(terms) <= cap_scaled)

        m2.Minimize(sum(obj2))
        s2 = cp_model.CpSolver()
        s2.parameters.max_time_in_seconds = half_budget
        s2.parameters.random_seed = (abs(int(seed)) + 1) % 2_147_483_647
        s2.parameters.num_search_workers = 1
        st2 = s2.Solve(m2)
        elapsed = round(time.perf_counter() - started, 4)

        if st2 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return SolveOutcome(
                status=SolverStatus.INFEASIBLE if st2 == cp_model.INFEASIBLE else SolverStatus.UNKNOWN,
                placements=tuple(),
                objective=ObjectiveComponents(unassigned_count=len(instance.meetings)),
                elapsed_seconds=elapsed,
                solver_version=self.BASELINE_VERSION,
                seed=seed,
                termination_reason="Phase 2 (faculty assignment) failed.",
            )

        placements: list[PlacementDTO] = []
        for meeting in instance.meetings:
            mid = meeting.meeting_id
            if s2.Value(unassigned_vars[mid]) == 1:
                placements.append(
                    PlacementDTO(
                        meeting_id=mid,
                        day_index=None,
                        start_slot=None,
                        room_id=None,
                        faculty_id=None,
                        is_unassigned=True,
                    )
                )
                continue
            d, s, rid = fixed_time_room[mid]
            chosen_f: int | None = None
            for (k_mid, fid), fv in fac_vars.items():
                if k_mid == mid and s2.Value(fv) == 1:
                    chosen_f = fid
                    break
            placements.append(
                PlacementDTO(
                    meeting_id=mid,
                    day_index=d,
                    start_slot=s,
                    room_id=rid,
                    faculty_id=chosen_f,
                    is_unassigned=chosen_f is None,
                )
            )

        placements_tuple = tuple(placements)
        objective = self.evaluator.evaluate(instance, placements_tuple)
        final_status = (
            SolverStatus.FEASIBLE
            if objective.unassigned_count == 0
            else SolverStatus.INFEASIBLE
        )
        return SolveOutcome(
            status=final_status,
            placements=placements_tuple,
            objective=objective,
            elapsed_seconds=elapsed,
            solver_version=self.BASELINE_VERSION,
            seed=seed,
            termination_reason=(
                f"Phased CP-SAT completed ({final_status.value}, unassigned={objective.unassigned_count}, "
                f"soft penalty={objective.total_soft_penalty})"
            ),
        )
