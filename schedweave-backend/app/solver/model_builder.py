"""Joint CP-SAT timetabling formulation using Google OR-Tools (PRD §10.1-10.2).

Decides time slot, room, and faculty simultaneously with:
- Static domain & eligibility pruning (H05, H06, H07, H08, room blocks, faculty blocks)
- Exact `NoOverlap` interval constraints for rooms (H02), faculty (H03), sections (H04)
- Exact faculty unit load caps (H06)
- Optional warm-start solution hints (FR-GEN-4)
- Optional partial scheduling and minimal-movement repair objective terms
- Deterministic seeds and bounded wall-clock budgets
"""

from __future__ import annotations

from collections import defaultdict
import time
from typing import Any

from ortools.sat.python import cp_model

from app.solver.dto import (
    InstanceDTO,
    MeetingRequirementDTO,
    ObjectiveComponents,
    PlacementDTO,
    SolveOutcome,
    SolverStatus,
    resolve_meeting_hours_and_slots,
)
from app.solver.quality import ScheduleQualityEvaluator


def _map_cp_status(cp_status: int) -> SolverStatus:
    if cp_status == cp_model.OPTIMAL:
        return SolverStatus.OPTIMAL
    if cp_status == cp_model.FEASIBLE:
        return SolverStatus.FEASIBLE
    if cp_status == cp_model.INFEASIBLE:
        return SolverStatus.INFEASIBLE
    if cp_status == cp_model.MODEL_INVALID:
        return SolverStatus.MODEL_INVALID
    return SolverStatus.UNKNOWN


def _slot_range_blocked(
    day: int,
    start: int,
    dur: int,
    blocked: frozenset[tuple[int, int]],
) -> bool:
    return any((day, s) in blocked for s in range(start, start + dur))


class JointCPSATModelBuilder:
    """Joint CP-SAT formulation deciding time, room, and faculty simultaneously (PRD §10.1-10.2)."""

    MODEL_VERSION = "joint-cpsat-v1.0.0"

    def __init__(self, evaluator: ScheduleQualityEvaluator | None = None) -> None:
        self.evaluator = evaluator or ScheduleQualityEvaluator()

    def _eligible_rooms(self, instance: InstanceDTO, meeting: MeetingRequirementDTO) -> list[int | None]:
        if meeting.modality == "Online":
            return [None]
        return [
            r.room_id
            for r in instance.rooms
            if r.capacity >= meeting.expected_size
            and (meeting.required_room_type is None or r.room_type == meeting.required_room_type)
        ]

    def _eligible_faculty(self, instance: InstanceDTO, meeting: MeetingRequirementDTO) -> list[int]:
        return [
            f.faculty_id
            for f in instance.faculty
            if meeting.course_id in f.qualified_course_ids
            and (f.max_units - f.deloading_units) >= meeting.units - 1e-6
        ]

    def solve(
        self,
        instance: InstanceDTO,
        *,
        time_limit_seconds: float = 60.0,
        seed: int = 42,
        num_workers: int = 1,
        hints: tuple[PlacementDTO, ...] | None = None,
        allow_partial: bool = False,
        baseline: tuple[PlacementDTO, ...] | None = None,
        frozen_meeting_ids: frozenset[int] = frozenset(),
        max_moved_events: int | None = None,
    ) -> SolveOutcome:
        started = time.perf_counter()
        model = cp_model.CpModel()

        rooms_by_id = {r.room_id: r for r in instance.rooms}
        faculty_by_id = {f.faculty_id: f for f in instance.faculty}
        hints_by_mid = {p.meeting_id: p for p in hints} if hints else {}
        baseline_by_mid = {p.meeting_id: p for p in baseline} if baseline else {}

        w_pref = max(1, int(round(instance.soft_weights.get("S02", 75) / 10)))
        w_room = max(1, int(round(instance.soft_weights.get("S05", 30) / 10)))
        w_fair = max(1, int(round(instance.soft_weights.get("S03", 60) / 5)))

        # Per-meeting decision variables
        # time_vars[(mid, day, start)] -> BoolVar
        time_vars: dict[tuple[int, int, int], cp_model.IntVar] = {}
        # room_vars[(mid, room_id)] -> BoolVar
        room_vars: dict[tuple[int, int | None], cp_model.IntVar] = {}
        # fac_vars[(mid, fac_id)] -> BoolVar
        fac_vars: dict[tuple[int, int], cp_model.IntVar] = {}
        # unassigned_vars[mid] -> BoolVar (only if allow_partial or non-mandatory)
        unassigned_vars: dict[int, cp_model.IntVar] = {}
        # moved_vars[mid] -> BoolVar (only when baseline is provided)
        moved_vars: dict[int, cp_model.IntVar] = {}

        # Slot-occupancy clique lists for exact H02 (room), H03 (faculty), H04 (section) NoOverlap
        room_slot_vars: dict[tuple[int, int, int], list[cp_model.IntVar]] = defaultdict(list)
        fac_slot_vars: dict[tuple[int, int, int], list[cp_model.IntVar]] = defaultdict(list)
        sec_slot_vars: dict[tuple[int, int, int], list[cp_model.IntVar]] = defaultdict(list)
        # Faculty unit load tracking (scaled x10 for integer precision)
        fac_load_terms: dict[int, list[Any]] = defaultdict(list)

        objective_terms: list[Any] = []

        for meeting in instance.meetings:
            mid = meeting.meeting_id
            can_skip = allow_partial or not meeting.is_mandatory

            # Determine pinned / frozen placement if applicable
            forced_placement: tuple[int, int, int | None, int | None] | None = None
            if meeting.is_pinned and meeting.pinned_placement is not None:
                forced_placement = meeting.pinned_placement
            elif mid in frozen_meeting_ids and mid in baseline_by_mid:
                bp = baseline_by_mid[mid]
                if not bp.is_unassigned and bp.day_index is not None and bp.start_slot is not None:
                    forced_placement = (bp.day_index, bp.start_slot, bp.room_id, bp.faculty_id)

            # Eligible rooms (H05)
            elig_rooms = self._eligible_rooms(instance, meeting)
            if forced_placement is not None and forced_placement[2] is not None:
                elig_rooms = [forced_placement[2]] if forced_placement[2] in elig_rooms else []

            # Eligible faculty (H06) + per-faculty effective duration (supports prof LEC/LAB overrides & 1-9h straight blocks)
            raw_elig_faculty = self._eligible_faculty(instance, meeting)
            if forced_placement is not None and forced_placement[3] is not None:
                raw_elig_faculty = [forced_placement[3]] if forced_placement[3] in raw_elig_faculty else []

            elig_faculty: list[int] = []
            fac_dur: dict[int, int] = {}
            for fid in raw_elig_faculty:
                fac = faculty_by_id[fid]
                _lh, _labh, d_slots = resolve_meeting_hours_and_slots(
                    meeting, fac, instance.slot_granularity_minutes
                )
                max_consec_slots = max(2, fac.max_consecutive_hours * 2)
                if d_slots > max_consec_slots:
                    continue
                if forced_placement is not None:
                    if forced_placement[1] + d_slots > instance.slots_per_day:
                        continue
                else:
                    if not any(s + d_slots <= instance.slots_per_day for s in instance.allowed_start_slots):
                        continue
                elig_faculty.append(fid)
                fac_dur[fid] = d_slots

            # Eligible time slots (H07) — bounded by shortest eligible faculty duration
            if forced_placement is not None:
                cand_slots = [(forced_placement[0], forced_placement[1])]
            elif elig_faculty:
                min_dur = min(fac_dur.values())
                cand_slots = [
                    (d, s)
                    for d in instance.teaching_days
                    for s in instance.allowed_start_slots
                    if s + min_dur <= instance.slots_per_day
                ]
            else:
                cand_slots = []

            # Check if statically impossible
            if not cand_slots or not elig_rooms or not elig_faculty:
                if can_skip:
                    u_var = model.NewConstant(1)
                    unassigned_vars[mid] = u_var
                    objective_terms.append(1_000_000 * u_var)
                    continue
                return SolveOutcome(
                    status=SolverStatus.INFEASIBLE,
                    placements=tuple(),
                    objective=ObjectiveComponents(unassigned_count=len(instance.meetings)),
                    elapsed_seconds=round(time.perf_counter() - started, 4),
                    solver_version=self.MODEL_VERSION,
                    seed=seed,
                    termination_reason=f"Empty feasible domain for meeting {meeting.course_code or mid} (rooms={len(elig_rooms)}, faculty={len(elig_faculty)}, slots={len(cand_slots)})",
                )

            u_var: cp_model.IntVar | None = None
            if can_skip:
                u_var = model.NewBoolVar(f"unassigned_m{mid}")
                unassigned_vars[mid] = u_var
                objective_terms.append(1_000_000 * u_var)

            distinct_durs = sorted(set(fac_dur.values()))
            uniform_dur = distinct_durs[0] if len(distinct_durs) == 1 else None

            # Create time slot BoolVars & section NoOverlap cliques (H04 when duration is uniform across faculty)
            m_time_vars: list[cp_model.IntVar] = []
            hint_p = hints_by_mid.get(mid)
            for d, s in cand_slots:
                tv = model.NewBoolVar(f"t_m{mid}_d{d}_s{s}")
                time_vars[(mid, d, s)] = tv
                m_time_vars.append(tv)
                if hint_p and not hint_p.is_unassigned and hint_p.day_index == d and hint_p.start_slot == s:
                    model.AddHint(tv, 1)
                if uniform_dur is not None:
                    for sec_id in meeting.section_ids:
                        for h in range(s, s + uniform_dur):
                            sec_slot_vars[(sec_id, d, h)].append(tv)

            # Create faculty BoolVars (H06) & faculty-slot (+ variable-duration section) occupancy cliques (H03, H04)
            m_fac_vars: list[cp_model.IntVar] = []
            single_fac = len(elig_faculty) == 1
            units_scaled = max(1, int(round(meeting.units * 10)))
            for fid in elig_faculty:
                fv = model.NewBoolVar(f"f_m{mid}_f{fid}")
                fac_vars[(mid, fid)] = fv
                m_fac_vars.append(fv)
                fac_load_terms[fid].append(units_scaled * fv)
                if hint_p and not hint_p.is_unassigned and hint_p.faculty_id == fid:
                    model.AddHint(fv, 1)
                fac = faculty_by_id[fid]
                d_f = fac_dur[fid]
                for d, s in cand_slots:
                    tv = time_vars[(mid, d, s)]
                    if s + d_f > instance.slots_per_day or _slot_range_blocked(d, s, d_f, fac.hard_unavailable_slots):
                        # Runs past operating hours or overlaps hard faculty unavailability (H03 / H07)
                        model.Add(tv + fv <= 1)
                    else:
                        if single_fac and u_var is None:
                            active_fd = tv
                        else:
                            active_fd = model.NewBoolVar(f"tf_m{mid}_f{fid}_d{d}_s{s}")
                            # Sufficient lower-bound linearization: non-negative cost + AtMostOne cap
                            model.Add(active_fd >= tv + fv - 1)
                        for h in range(s, s + d_f):
                            fac_slot_vars[(fid, d, h)].append(active_fd)
                            if uniform_dur is None:
                                for sec_id in meeting.section_ids:
                                    sec_slot_vars[(sec_id, d, h)].append(active_fd)
                        disutil = fac.slot_disutilities.get((d, s), 4)
                        if disutil > 0:
                            objective_terms.append(disutil * w_pref * active_fd)

            # Duration indicator variables when qualified professors have different LEC/LAB totals for this subject
            dur_bools: dict[int, cp_model.IntVar] = {}
            if uniform_dur is None:
                for d_val in distinct_durs:
                    dv = model.NewBoolVar(f"dur_m{mid}_{d_val}")
                    matching_fvs = [fac_vars[(mid, fid)] for fid in elig_faculty if fac_dur[fid] == d_val]
                    model.Add(dv == sum(matching_fvs))
                    dur_bools[d_val] = dv

            # Create room BoolVars (H05) & room-slot occupancy cliques (H02, H08)
            m_room_vars: list[cp_model.IntVar] = []
            single_room = len(elig_rooms) == 1
            for rid in elig_rooms:
                rv = model.NewBoolVar(f"r_m{mid}_r{rid}")
                room_vars[(mid, rid)] = rv
                m_room_vars.append(rv)
                if hint_p and not hint_p.is_unassigned and hint_p.room_id == rid:
                    model.AddHint(rv, 1)
                if rid is not None:
                    room = rooms_by_id[rid]
                    excess = max(0, room.capacity - meeting.expected_size)
                    if excess > 0:
                        objective_terms.append(excess * w_room * rv)
                    if uniform_dur is not None:
                        for d, s in cand_slots:
                            tv = time_vars[(mid, d, s)]
                            if _slot_range_blocked(d, s, uniform_dur, room.blocked_slots):
                                model.Add(tv + rv <= 1)
                            elif single_room and u_var is None:
                                for h in range(s, s + uniform_dur):
                                    room_slot_vars[(rid, d, h)].append(tv)
                            else:
                                active_rd = model.NewBoolVar(f"tr_m{mid}_r{rid}_d{d}_s{s}")
                                model.Add(active_rd >= tv + rv - 1)
                                for h in range(s, s + uniform_dur):
                                    room_slot_vars[(rid, d, h)].append(active_rd)
                    else:
                        for d_val, dv in dur_bools.items():
                            for d, s in cand_slots:
                                if s + d_val > instance.slots_per_day:
                                    continue
                                tv = time_vars[(mid, d, s)]
                                if _slot_range_blocked(d, s, d_val, room.blocked_slots):
                                    model.Add(tv + rv + dv <= 2)
                                else:
                                    active_rd_d = model.NewBoolVar(f"trd_m{mid}_r{rid}_d{d}_s{s}_l{d_val}")
                                    model.Add(active_rd_d >= tv + rv + dv - 2)
                                    for h in range(s, s + d_val):
                                        room_slot_vars[(rid, d, h)].append(active_rd_d)

            # H01: Exactly one time, one room, one faculty (or unassigned if allowed)
            if u_var is not None:
                model.AddExactlyOne(m_time_vars + [u_var])
                model.AddExactlyOne(m_room_vars + [u_var])
                model.AddExactlyOne(m_fac_vars + [u_var])
            else:
                model.AddExactlyOne(m_time_vars)
                model.AddExactlyOne(m_room_vars)
                model.AddExactlyOne(m_fac_vars)

            # Minimal-change repair movement indicator (when baseline provided)
            if mid in baseline_by_mid:
                bp = baseline_by_mid[mid]
                if not bp.is_unassigned and bp.day_index is not None and bp.start_slot is not None:
                    same_t = time_vars.get((mid, bp.day_index, bp.start_slot))
                    same_r = room_vars.get((mid, bp.room_id))
                    same_f = fac_vars.get((mid, bp.faculty_id)) if bp.faculty_id is not None else None
                    mv = model.NewBoolVar(f"moved_m{mid}")
                    moved_vars[mid] = mv
                    if same_t is not None and same_r is not None and same_f is not None:
                        # unchanged iff same_t & same_r & same_f
                        model.AddBoolAnd([same_t, same_r, same_f]).OnlyEnforceIf(mv.Not())
                        model.AddBoolOr([same_t.Not(), same_r.Not(), same_f.Not()]).OnlyEnforceIf(mv)
                    else:
                        model.Add(mv == 1)
                    objective_terms.append(10_000 * mv)

        # H02: Room NoOverlap (exact discrete slot cliques)
        for vars_at_slot in room_slot_vars.values():
            if len(vars_at_slot) > 1:
                model.AddAtMostOne(vars_at_slot)

        # H03: Faculty NoOverlap (exact discrete slot cliques)
        for vars_at_slot in fac_slot_vars.values():
            if len(vars_at_slot) > 1:
                model.AddAtMostOne(vars_at_slot)

        # H04: Section NoOverlap (exact discrete slot cliques)
        for vars_at_slot in sec_slot_vars.values():
            if len(vars_at_slot) > 1:
                model.AddAtMostOne(vars_at_slot)

        # H09: Split weekly sessions of the same offering (e.g., 1h+1h or 1.5h+1.5h)
        # must land on distinct days and share the same professor when required.
        meetings_by_offering: dict[int, list[MeetingRequirementDTO]] = defaultdict(list)
        for m in instance.meetings:
            meetings_by_offering[m.offering_id].append(m)

        for off_meetings in meetings_by_offering.values():
            if len(off_meetings) <= 1:
                continue
            # Distinct days for split sessions of the same offering (when enough teaching days exist)
            if len(instance.teaching_days) >= len(off_meetings):
                for d in instance.teaching_days:
                    day_tvs = [
                        tv
                        for m in off_meetings
                        for (k_mid, k_d, _s), tv in time_vars.items()
                        if k_mid == m.meeting_id and k_d == d
                    ]
                    if len(day_tvs) > 1:
                        model.AddAtMostOne(day_tvs)

            # Same faculty across coupled split sessions
            coupled = [m for m in off_meetings if m.same_faculty_required]
            if len(coupled) > 1:
                anchor = coupled[0]
                anchor_fids = {fid for (k_mid, fid) in fac_vars if k_mid == anchor.meeting_id}
                for peer in coupled[1:]:
                    peer_fids = {fid for (k_mid, fid) in fac_vars if k_mid == peer.meeting_id}
                    for fid in anchor_fids | peer_fids:
                        a_var = fac_vars.get((anchor.meeting_id, fid))
                        p_var = fac_vars.get((peer.meeting_id, fid))
                        if a_var is not None and p_var is not None:
                            model.Add(a_var == p_var)
                        elif a_var is not None:
                            model.Add(a_var == 0)
                        elif p_var is not None:
                            model.Add(p_var == 0)

        # H06: Faculty maximum consecutive teaching hours (rolling window — allows up to 9h straight if configured)
        for fac in instance.faculty:
            max_consec_slots = max(2, fac.max_consecutive_hours * 2)
            if max_consec_slots >= instance.slots_per_day:
                continue
            fid = fac.faculty_id
            for d in instance.teaching_days:
                for start_h in range(0, instance.slots_per_day - max_consec_slots):
                    window_slots = range(start_h, start_h + max_consec_slots + 1)
                    if all(fac_slot_vars.get((fid, d, h)) for h in window_slots):
                        window_vars = [v for h in window_slots for v in fac_slot_vars[(fid, d, h)]]
                        model.Add(sum(window_vars) <= max_consec_slots)

        # H06: Faculty maximum unit loads & S03 minimax fairness spread
        load_pct_vars: list[cp_model.IntVar] = []
        for fac in instance.faculty:
            fid = fac.faculty_id
            cap_scaled = max(1, int(round(max(0.0, fac.max_units - fac.deloading_units) * 10)))
            terms = fac_load_terms.get(fid, [])
            if terms:
                load_var = model.NewIntVar(0, cap_scaled, f"load_f{fid}")
                model.Add(load_var == sum(terms))
                pct_var = model.NewIntVar(0, 100, f"load_pct_f{fid}")
                model.AddDivisionEquality(pct_var, load_var * 100, cap_scaled)
                load_pct_vars.append(pct_var)
            else:
                load_pct_vars.append(model.NewConstant(0))

        if len(load_pct_vars) > 1:
            max_pct = model.NewIntVar(0, 100, "max_fac_load_pct")
            min_pct = model.NewIntVar(0, 100, "min_fac_load_pct")
            model.AddMaxEquality(max_pct, load_pct_vars)
            model.AddMinEquality(min_pct, load_pct_vars)
            objective_terms.append((max_pct - min_pct) * w_fair)

        # Optional repair movement budget
        if max_moved_events is not None and moved_vars:
            model.Add(sum(moved_vars.values()) <= max_moved_events)

        if objective_terms:
            model.Minimize(sum(objective_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = max(0.5, float(time_limit_seconds))
        solver.parameters.random_seed = abs(int(seed)) % 2_147_483_647
        solver.parameters.num_search_workers = max(1, int(num_workers))

        cp_status = solver.Solve(model)
        status = _map_cp_status(cp_status)
        elapsed = round(time.perf_counter() - started, 4)

        if status not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
            return SolveOutcome(
                status=status,
                placements=tuple(),
                objective=ObjectiveComponents(unassigned_count=len(instance.meetings)),
                elapsed_seconds=elapsed,
                solver_version=self.MODEL_VERSION,
                seed=seed,
                termination_reason=f"OR-Tools CP-SAT terminated with status {status.value}",
                best_bound=None,
            )

        placements: list[PlacementDTO] = []
        for meeting in instance.meetings:
            mid = meeting.meeting_id
            if mid in unassigned_vars and solver.Value(unassigned_vars[mid]) == 1:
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

            chosen_day: int | None = None
            chosen_slot: int | None = None
            for (k_mid, d, s), tv in time_vars.items():
                if k_mid == mid and solver.Value(tv) == 1:
                    chosen_day, chosen_slot = d, s
                    break

            chosen_room: int | None = None
            for (k_mid, rid), rv in room_vars.items():
                if k_mid == mid and solver.Value(rv) == 1:
                    chosen_room = rid
                    break

            chosen_fac: int | None = None
            for (k_mid, fid), fv in fac_vars.items():
                if k_mid == mid and solver.Value(fv) == 1:
                    chosen_fac = fid
                    break

            placements.append(
                PlacementDTO(
                    meeting_id=mid,
                    day_index=chosen_day,
                    start_slot=chosen_slot,
                    room_id=chosen_room,
                    faculty_id=chosen_fac,
                    is_unassigned=chosen_day is None or chosen_slot is None,
                )
            )

        placements_tuple = tuple(placements)
        objective = self.evaluator.evaluate(instance, placements_tuple, baseline=baseline)
        return SolveOutcome(
            status=status,
            placements=placements_tuple,
            objective=objective,
            elapsed_seconds=elapsed,
            solver_version=self.MODEL_VERSION,
            seed=seed,
            termination_reason=f"OR-Tools CP-SAT {status.value} ({len(placements_tuple)} meetings, soft penalty {objective.total_soft_penalty})",
            best_bound=round(float(solver.BestObjectiveBound()), 2) if objective_terms else 0.0,
        )
