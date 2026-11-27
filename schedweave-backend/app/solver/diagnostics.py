"""Proof-aware infeasibility core extractor & relaxation advisor using CP-SAT assumptions (PRD §7.7, §10.5)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from ortools.sat.python import cp_model

from app.solver.dto import InstanceDTO, SolverStatus
from app.solver.validator import IndependentScheduleValidator


@dataclass(frozen=True, slots=True)
class ConflictCoreGroup:
    rule_key: str
    human_name: str
    detail: str
    evidence_kind: str  # PROVEN_CORE | PRECHECK_BOUND | HEURISTIC_PROBE
    affected_count: int = 1


@dataclass(frozen=True, slots=True)
class CandidateRelaxation:
    title: str
    effect: str
    impact: str
    requires_approval: bool = True


@dataclass(frozen=True, slots=True)
class InfeasibilityDiagnosis:
    solver_status: SolverStatus
    is_mathematically_proven: bool
    conflict_groups: tuple[ConflictCoreGroup, ...]
    candidate_relaxations: tuple[CandidateRelaxation, ...]
    summary: str


RULE_HUMAN_NAMES: dict[str, str] = {
    "H01": "Mandatory meeting assignment",
    "H02": "Room time exclusivity",
    "H03": "Faculty time conflict",
    "H04": "Section cohort conflict",
    "H05": "Room suitability",
    "H06": "Faculty qualification & load",
    "H07": "Permitted teaching windows",
    "H08": "Locked institutional events & room closures",
}


class InfeasibilityDiagnosticEngine:
    """Proof-aware infeasibility core extractor & relaxation advisor (PRD §7.7, §10.5).

    Uses OR-Tools CP-SAT `AddAssumptions` + `SufficientAssumptionsForInfeasibility`
    and never labels an `UNKNOWN` (time-limited) solve as proven `INFEASIBLE`.
    """

    def __init__(self, validator: IndependentScheduleValidator | None = None) -> None:
        self.validator = validator or IndependentScheduleValidator()

    def diagnose(
        self,
        instance: InstanceDTO,
        *,
        time_limit_seconds: float = 15.0,
    ) -> InfeasibilityDiagnosis:
        # 1. Fast pre-solve structural checks
        precheck_violations = self.validator.run_presolve_sanity_checks(instance)

        # 2. Build assumption-annotated CP-SAT model grouped by rule H05/H06/H07/H08
        model = cp_model.CpModel()
        a_h05 = model.NewBoolVar("assume_H05_room_suitability")
        a_h06_qual = model.NewBoolVar("assume_H06_faculty_qualification")
        a_h06_load = model.NewBoolVar("assume_H06_faculty_load")
        a_h07 = model.NewBoolVar("assume_H07_teaching_windows")
        a_h08 = model.NewBoolVar("assume_H08_closures_and_locks")

        assumption_meta: dict[int, tuple[str, str]] = {
            a_h05.Index(): ("H05", "Strict room-type and capacity matching forces laboratory/room contention."),
            a_h06_qual.Index(): ("H06", "Course–faculty qualification matrix restricts eligible instructors."),
            a_h06_load.Index(): ("H06", "Faculty maximum teaching unit caps cannot absorb all required offerings."),
            a_h07.Index(): ("H07", "Permitted teaching days/hours leave insufficient parallel time slots."),
            a_h08.Index(): ("H08", "Room closures, faculty unavailability blocks, or pinned placements block feasible slots."),
        }

        all_days = list(instance.teaching_days) or [0, 1, 2, 3, 4]
        all_starts = list(instance.allowed_start_slots) or [0, 2, 4, 6, 10, 12, 14]
        rooms = list(instance.rooms)
        faculty = list(instance.faculty)

        if not rooms or not faculty or not instance.meetings:
            groups = tuple(
                ConflictCoreGroup(
                    rule_key=v.rule_key,
                    human_name=RULE_HUMAN_NAMES.get(v.rule_key, v.rule_key),
                    detail=v.message,
                    evidence_kind="PRECHECK_BOUND",
                    affected_count=1,
                )
                for v in precheck_violations
            )
            return InfeasibilityDiagnosis(
                solver_status=SolverStatus.INFEASIBLE if precheck_violations else SolverStatus.FEASIBLE,
                is_mathematically_proven=bool(precheck_violations),
                conflict_groups=groups,
                candidate_relaxations=self._build_relaxations(instance, groups),
                summary="Structural pre-check completed on active term resources.",
            )

        room_day_ivs: dict[tuple[int, int], list[cp_model.IntervalVar]] = defaultdict(list)
        fac_day_ivs: dict[tuple[int, int], list[cp_model.IntervalVar]] = defaultdict(list)
        sec_day_ivs: dict[tuple[int, int], list[cp_model.IntervalVar]] = defaultdict(list)
        fac_load_terms: dict[int, list[cp_model.LinearExpr]] = defaultdict(list)

        for m in instance.meetings:
            mid = m.meeting_id
            dur = max(1, m.duration_slots)
            t_vars: list[cp_model.IntVar] = []
            r_vars: list[cp_model.IntVar] = []
            f_vars: list[cp_model.IntVar] = []

            t_lookup: dict[tuple[int, int], cp_model.IntVar] = {}
            for d in all_days:
                for s in all_starts:
                    tv = model.NewBoolVar(f"dt_m{mid}_d{d}_s{s}")
                    t_vars.append(tv)
                    t_lookup[(d, s)] = tv
                    if s + dur > instance.slots_per_day + 2:
                        model.Add(tv == 0).OnlyEnforceIf(a_h07)
                    for sec_id in m.section_ids:
                        iv = model.NewOptionalFixedSizeIntervalVar(s, dur, tv, f"ds_m{mid}_{sec_id}_{d}_{s}")
                        sec_day_ivs[(sec_id, d)].append(iv)

            for r in rooms:
                rv = model.NewBoolVar(f"dr_m{mid}_r{r.room_id}")
                r_vars.append(rv)
                incompatible = r.capacity < m.expected_size or (
                    m.required_room_type is not None and r.room_type != m.required_room_type
                )
                if incompatible and m.modality != "Online":
                    model.Add(rv == 0).OnlyEnforceIf(a_h05)
                for (d, s), tv in t_lookup.items():
                    if any((d, sl) in r.blocked_slots for sl in range(s, s + dur)):
                        model.Add(tv + rv <= 1).OnlyEnforceIf(a_h08)
                    act = model.NewBoolVar(f"dtr_m{mid}_r{r.room_id}_{d}_{s}")
                    model.AddBoolAnd([tv, rv]).OnlyEnforceIf(act)
                    model.AddBoolOr([tv.Not(), rv.Not()]).OnlyEnforceIf(act.Not())
                    iv = model.NewOptionalFixedSizeIntervalVar(s, dur, act, f"drm_m{mid}_{r.room_id}_{d}_{s}")
                    room_day_ivs[(r.room_id, d)].append(iv)

            units_scaled = max(1, int(round(m.units * 10)))
            for f in faculty:
                fv = model.NewBoolVar(f"df_m{mid}_f{f.faculty_id}")
                f_vars.append(fv)
                fac_load_terms[f.faculty_id].append(units_scaled * fv)
                if m.course_id not in f.qualified_course_ids:
                    model.Add(fv == 0).OnlyEnforceIf(a_h06_qual)
                for (d, s), tv in t_lookup.items():
                    if any((d, sl) in f.hard_unavailable_slots for sl in range(s, s + dur)):
                        model.Add(tv + fv <= 1).OnlyEnforceIf(a_h08)
                    act = model.NewBoolVar(f"dtf_m{mid}_f{f.faculty_id}_{d}_{s}")
                    model.AddBoolAnd([tv, fv]).OnlyEnforceIf(act)
                    model.AddBoolOr([tv.Not(), fv.Not()]).OnlyEnforceIf(act.Not())
                    iv = model.NewOptionalFixedSizeIntervalVar(s, dur, act, f"dfc_m{mid}_{f.faculty_id}_{d}_{s}")
                    fac_day_ivs[(f.faculty_id, d)].append(iv)

            if m.is_pinned and m.pinned_placement is not None:
                pd, ps, pr, pf = m.pinned_placement
                if (pd, ps) in t_lookup:
                    model.Add(t_lookup[(pd, ps)] == 1).OnlyEnforceIf(a_h08)
                else:
                    model.Add(a_h08 == 0)

            model.AddExactlyOne(t_vars)
            model.AddExactlyOne(r_vars)
            model.AddExactlyOne(f_vars)

        for ivs in room_day_ivs.values():
            if len(ivs) > 1:
                model.AddNoOverlap(ivs)
        for ivs in fac_day_ivs.values():
            if len(ivs) > 1:
                model.AddNoOverlap(ivs)
        for ivs in sec_day_ivs.values():
            if len(ivs) > 1:
                model.AddNoOverlap(ivs)

        for f in faculty:
            terms = fac_load_terms.get(f.faculty_id, [])
            if terms:
                cap_scaled = max(0, int(round(max(0.0, f.max_units - f.deloading_units) * 10)))
                model.Add(sum(terms) <= cap_scaled).OnlyEnforceIf(a_h06_load)

        model.AddAssumptions([a_h05, a_h06_qual, a_h06_load, a_h07, a_h08])

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = max(1.0, float(time_limit_seconds))
        solver.parameters.num_search_workers = 1
        cp_status = solver.Solve(model)

        if cp_status == cp_model.INFEASIBLE:
            sufficient_core = list(solver.SufficientAssumptionsForInfeasibility())
            groups: list[ConflictCoreGroup] = []
            seen_keys: set[str] = set()
            for lit_idx in sufficient_core:
                if lit_idx in assumption_meta:
                    rkey, desc = assumption_meta[lit_idx]
                    if rkey not in seen_keys:
                        seen_keys.add(rkey)
                        groups.append(
                            ConflictCoreGroup(
                                rule_key=rkey,
                                human_name=RULE_HUMAN_NAMES.get(rkey, rkey),
                                detail=desc,
                                evidence_kind="PROVEN_CORE",
                                affected_count=len(instance.meetings),
                            )
                        )
            for v in precheck_violations:
                if v.rule_key not in seen_keys:
                    seen_keys.add(v.rule_key)
                    groups.append(
                        ConflictCoreGroup(
                            rule_key=v.rule_key,
                            human_name=RULE_HUMAN_NAMES.get(v.rule_key, v.rule_key),
                            detail=v.message,
                            evidence_kind="PRECHECK_BOUND",
                            affected_count=1,
                        )
                    )
            groups_tuple = tuple(groups)
            return InfeasibilityDiagnosis(
                solver_status=SolverStatus.INFEASIBLE,
                is_mathematically_proven=True,
                conflict_groups=groups_tuple,
                candidate_relaxations=self._build_relaxations(instance, groups_tuple),
                summary=(
                    f"OR-Tools CP-SAT mathematically proved infeasibility with a sufficient "
                    f"assumption core of {len(groups_tuple)} constraint group(s)."
                ),
            )

        if cp_status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            # Model is actually feasible — surface structural capacity pressure notes (non-blocking)
            pressure_groups = self._capacity_pressure_groups(instance)
            return InfeasibilityDiagnosis(
                solver_status=SolverStatus.FEASIBLE,
                is_mathematically_proven=False,
                conflict_groups=pressure_groups,
                candidate_relaxations=self._build_relaxations(instance, pressure_groups),
                summary="OR-Tools CP-SAT confirmed the current term model is FEASIBLE (no proven hard-constraint conflict).",
            )

        # Time-limited UNKNOWN: NEVER claim proven infeasibility (PRD §10.5)
        unknown_groups = tuple(
            ConflictCoreGroup(
                rule_key=v.rule_key,
                human_name=RULE_HUMAN_NAMES.get(v.rule_key, v.rule_key),
                detail=v.message,
                evidence_kind="PRECHECK_BOUND",
                affected_count=1,
            )
            for v in precheck_violations
        )
        return InfeasibilityDiagnosis(
            solver_status=SolverStatus.UNKNOWN,
            is_mathematically_proven=False,
            conflict_groups=unknown_groups,
            candidate_relaxations=self._build_relaxations(instance, unknown_groups),
            summary="Diagnostic time limit reached before proving feasibility or infeasibility (UNKNOWN).",
        )

    def _capacity_pressure_groups(self, instance: InstanceDTO) -> tuple[ConflictCoreGroup, ...]:
        lab_meetings = [m for m in instance.meetings if m.required_room_type == "Computer Laboratory"]
        lab_rooms = [r for r in instance.rooms if r.room_type == "Computer Laboratory"]
        blocked_rooms = [r for r in instance.rooms if r.blocked_slots]
        groups = [
            ConflictCoreGroup(
                rule_key="H05",
                human_name="Room suitability",
                detail=(
                    f"{len(lab_meetings)} offering(s) require Computer Laboratory rooms across "
                    f"{len(lab_rooms)} active laboratory room(s) — currently feasible."
                ),
                evidence_kind="PRECHECK_BOUND",
                affected_count=len(lab_meetings),
            ),
            ConflictCoreGroup(
                rule_key="H07",
                human_name="Permitted teaching windows",
                detail=f"{len(instance.teaching_days)} teaching day(s) × {len(instance.allowed_start_slots)} start slot(s) configured.",
                evidence_kind="PRECHECK_BOUND",
                affected_count=len(instance.meetings),
            ),
        ]
        if blocked_rooms:
            groups.append(
                ConflictCoreGroup(
                    rule_key="H08",
                    human_name="Locked institutional events & room closures",
                    detail=f"{len(blocked_rooms)} room(s) have active unavailability blocks reducing peak slack.",
                    evidence_kind="PRECHECK_BOUND",
                    affected_count=len(blocked_rooms),
                )
            )
        return tuple(groups)

    def _build_relaxations(
        self,
        instance: InstanceDTO,
        groups: tuple[ConflictCoreGroup, ...],
    ) -> tuple[CandidateRelaxation, ...]:
        keys = {g.rule_key for g in groups}
        relaxations: list[CandidateRelaxation] = []
        if "H05" in keys:
            relaxations.append(
                CandidateRelaxation(
                    title="Authorize compatible overflow room or hybrid lecture split",
                    effect="Relieves room-type and capacity pressure on laboratory courses",
                    impact="Requires department chair approval",
                )
            )
        if "H06" in keys:
            relaxations.append(
                CandidateRelaxation(
                    title="Expand course–faculty qualification matrix or authorize overload exception",
                    effect="Adds eligible faculty capacity to cover blocked offerings",
                    impact="Requires Dean & HR workload approval",
                )
            )
        if "H08" in keys:
            relaxations.append(
                CandidateRelaxation(
                    title="Reschedule planned room maintenance or review pinned institutional locks",
                    effect="Releases blocked laboratory slots during peak teaching hours",
                    impact="Requires facilities / registrar coordination",
                )
            )
        if "H07" in keys or not relaxations:
            relaxations.append(
                CandidateRelaxation(
                    title="Extend permitted teaching window (e.g., Saturday or late-afternoon block)",
                    effect=f"Expands weekly slot grid beyond current {len(instance.teaching_days)} teaching days",
                    impact="Affects campus operating schedule",
                )
            )
        return tuple(relaxations)
