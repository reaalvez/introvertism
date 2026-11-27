"""Unit tests for all SchedWeave OR-Tools CP-SAT, ALNS, Repair, Diagnostics, and Baseline engines."""

import unittest

from app.solver.alns import ALNSConfig, AdaptiveALNSImprover
from app.solver.baselines.phased_cpsat import PhasedCPSATBaseline
from app.solver.baselines.plain_ga import PlainGeneticAlgorithmBaseline
from app.solver.diagnostics import InfeasibilityDiagnosticEngine
from app.solver.dto import (
    FacultyDTO,
    InstanceDTO,
    MeetingRequirementDTO,
    PlacementDTO,
    RoomDTO,
    SolverStatus,
)
from app.solver.model_builder import JointCPSATModelBuilder
from app.solver.repair import MinimalChangeRepairEngine, RepairSpec
from app.solver.validator import IndependentScheduleValidator


def _build_pilot_instance(*, make_infeasible_lab: bool = False) -> InstanceDTO:
    rooms = [
        RoomDTO(
            room_id=1,
            room_type="Computer Laboratory",
            capacity=40,
            building="ICT Building",
            features=frozenset({"PCs", "Projector"}),
            blocked_slots=frozenset({(2, 10)}),  # Wed 13:00 maintenance
            code="ICT Lab 1",
        ),
        RoomDTO(
            room_id=2,
            room_type="Computer Laboratory",
            capacity=35,
            building="ICT Building",
            features=frozenset({"PCs", "Smart board"}),
            code="ICT Lab 2",
        ),
        RoomDTO(
            room_id=3,
            room_type="Lecture Room",
            capacity=45,
            building="Academic Building",
            features=frozenset({"Projector"}),
            code="ACAD 302",
        ),
    ]
    if make_infeasible_lab:
        # Remove all Computer Laboratory rooms so H05 is provably infeasible
        rooms = [r for r in rooms if r.room_type != "Computer Laboratory"]

    faculty = (
        FacultyDTO(
            faculty_id=1,
            department_id=1,
            employment_status="FullTime",
            max_units=18.0,
            deloading_units=0.0,
            qualified_course_ids=frozenset({101, 102, 103}),
            hard_unavailable_slots=frozenset({(4, 14)}),
            slot_disutilities={(0, 0): 0, (1, 0): 0, (2, 0): 0, (4, 12): 8},
            full_name="Dr. Maria Santos",
        ),
        FacultyDTO(
            faculty_id=2,
            department_id=1,
            employment_status="FullTime",
            max_units=18.0,
            deloading_units=0.0,
            qualified_course_ids=frozenset({101, 102, 104}),
            hard_unavailable_slots=frozenset(),
            slot_disutilities={(0, 4): 0, (2, 4): 0},
            full_name="Prof. Angelo Reyes",
        ),
        FacultyDTO(
            faculty_id=3,
            department_id=2,
            employment_status="FullTime",
            max_units=18.0,
            deloading_units=0.0,
            qualified_course_ids=frozenset({103, 104, 105}),
            hard_unavailable_slots=frozenset(),
            slot_disutilities={(1, 2): 0, (3, 2): 0},
            full_name="Prof. Liza Cruz",
        ),
    )

    meetings = (
        MeetingRequirementDTO(1, 1, 101, (10,), 2, "Onsite", "Computer Laboratory", 34, units=3.0, course_code="IT 311"),
        MeetingRequirementDTO(2, 2, 102, (11,), 2, "Onsite", "Computer Laboratory", 32, units=3.0, course_code="CS 214"),
        MeetingRequirementDTO(3, 3, 103, (10,), 2, "Onsite", "Computer Laboratory", 34, units=3.0, course_code="IT 325"),
        MeetingRequirementDTO(4, 4, 104, (12,), 2, "Onsite", "Lecture Room", 35, units=3.0, course_code="CS 221"),
        MeetingRequirementDTO(5, 5, 105, (12,), 2, "Onsite", "Lecture Room", 35, units=3.0, course_code="GE 108"),
    )

    return InstanceDTO(
        term_id=1,
        timezone="Asia/Manila",
        input_hash="pilot-hash",
        policy_hash="policy-hash",
        slot_granularity_minutes=30,
        teaching_days=(0, 1, 2, 3, 4),
        slots_per_day=16,
        meetings=meetings,
        faculty=faculty,
        rooms=tuple(rooms),
        soft_weights={"S02": 75, "S03": 60, "S04": 45, "S05": 30},
        allowed_start_slots=(0, 2, 4, 6, 10, 12, 14),
    )


class TestSolverEngines(unittest.TestCase):
    def setUp(self) -> None:
        self.instance = _build_pilot_instance()
        self.validator = IndependentScheduleValidator()

    def test_joint_cpsat_produces_valid_zero_conflict_schedule(self) -> None:
        builder = JointCPSATModelBuilder()
        outcome = builder.solve(self.instance, time_limit_seconds=10.0, seed=42)
        self.assertIn(outcome.status, (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE))
        self.assertEqual(len(outcome.placements), len(self.instance.meetings))
        self.assertEqual(outcome.objective.unassigned_count, 0)

        report = self.validator.validate_schedule(self.instance, outcome.placements)
        self.assertTrue(report.is_valid, report.violations)
        self.assertEqual(report.hard_conflict_count, 0)

    def test_validator_catches_room_and_faculty_conflicts(self) -> None:
        # Force two meetings into identical room + faculty + day + slot
        bad_placements = (
            PlacementDTO(1, 0, 0, 1, 1, False),
            PlacementDTO(2, 0, 0, 1, 1, False),
            PlacementDTO(3, 1, 0, 1, 1, False),
            PlacementDTO(4, 2, 0, 3, 2, False),
            PlacementDTO(5, 3, 0, 3, 3, False),
        )
        report = self.validator.validate_schedule(self.instance, bad_placements)
        self.assertFalse(report.is_valid)
        rule_keys = {v.rule_key for v in report.violations}
        self.assertIn("H02", rule_keys)
        self.assertIn("H03", rule_keys)

    def test_adaptive_alns_preserves_monotonic_feasibility(self) -> None:
        builder = JointCPSATModelBuilder()
        incumbent = builder.solve(self.instance, time_limit_seconds=5.0, seed=42)
        checkpoints: list[tuple[int, str, float]] = []

        alns = AdaptiveALNSImprover(
            config=ALNSConfig(max_iterations=6, subproblem_time_limit_seconds=1.5),
            model_builder=builder,
            validator=self.validator,
        )
        improved = alns.improve(
            self.instance,
            incumbent,
            remaining_time_seconds=10.0,
            seed=42,
            on_checkpoint=lambda it, _el, op, _cand, best, _rew, _msg: checkpoints.append((it, op, best)),
        )
        self.assertIn(improved.status, (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE))
        self.assertLessEqual(
            improved.objective.lexicographic_key(),
            incumbent.objective.lexicographic_key(),
        )
        self.assertGreaterEqual(len(checkpoints), 2)
        report = self.validator.validate_schedule(self.instance, improved.placements)
        self.assertTrue(report.is_valid, report.violations)

    def test_minimal_change_repair_relocates_disrupted_room_with_minimal_moves(self) -> None:
        builder = JointCPSATModelBuilder()
        baseline_outcome = builder.solve(self.instance, time_limit_seconds=5.0, seed=42)
        baseline = baseline_outcome.placements

        # Close room 2 completely (block all slots) and repair only meetings using room 2
        disrupted_ids = frozenset(p.meeting_id for p in baseline if p.room_id == 2)
        if not disrupted_ids:
            disrupted_ids = frozenset({baseline[0].meeting_id})
            target_room = baseline[0].room_id
        else:
            target_room = 2

        all_blocked = frozenset((d, s) for d in range(5) for s in range(18))
        disrupted_rooms = tuple(
            RoomDTO(r.room_id, r.room_type, r.capacity, r.building, r.features, all_blocked if r.room_id == target_room else r.blocked_slots, r.code)
            for r in self.instance.rooms
        )
        disrupted_instance = InstanceDTO(
            term_id=self.instance.term_id,
            timezone=self.instance.timezone,
            input_hash=self.instance.input_hash,
            policy_hash=self.instance.policy_hash,
            slot_granularity_minutes=self.instance.slot_granularity_minutes,
            teaching_days=self.instance.teaching_days,
            slots_per_day=self.instance.slots_per_day,
            meetings=self.instance.meetings,
            faculty=self.instance.faculty,
            rooms=disrupted_rooms,
            soft_weights=self.instance.soft_weights,
            allowed_start_slots=self.instance.allowed_start_slots,
        )

        spec = RepairSpec(
            baseline_placements=baseline,
            frozen_meeting_ids=frozenset(),
            disrupted_meeting_ids=disrupted_ids,
        )
        repair_engine = MinimalChangeRepairEngine(model_builder=builder, validator=self.validator)
        repaired = repair_engine.repair(disrupted_instance, spec, time_limit_seconds=10.0, seed=42)

        self.assertIn(repaired.status, (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE))
        report = self.validator.validate_schedule(disrupted_instance, repaired.placements)
        self.assertTrue(report.is_valid, report.violations)
        moves = repair_engine.classify_moves(spec, repaired.placements)
        self.assertGreaterEqual(len(moves), len(disrupted_ids))
        self.assertTrue(all(p.room_id != target_room for p in repaired.placements if p.meeting_id in disrupted_ids))

    def test_diagnostics_proves_infeasibility_with_assumption_core(self) -> None:
        infeasible_inst = _build_pilot_instance(make_infeasible_lab=True)
        engine = InfeasibilityDiagnosticEngine(validator=self.validator)
        diag = engine.diagnose(infeasible_inst, time_limit_seconds=5.0)
        self.assertEqual(diag.solver_status, SolverStatus.INFEASIBLE)
        self.assertTrue(diag.is_mathematically_proven)
        rule_keys = {g.rule_key for g in diag.conflict_groups}
        self.assertIn("H05", rule_keys)
        self.assertGreater(len(diag.candidate_relaxations), 0)

    def test_baselines_phased_cpsat_and_plain_ga(self) -> None:
        phased = PhasedCPSATBaseline().solve(self.instance, time_limit_seconds=10.0, seed=42)
        self.assertEqual(phased.status, SolverStatus.FEASIBLE)
        self.assertTrue(self.validator.validate_schedule(self.instance, phased.placements).is_valid)

        ga = PlainGeneticAlgorithmBaseline(population_size=24, max_generations=50).solve(
            self.instance, time_limit_seconds=5.0, seed=42
        )
        self.assertEqual(len(ga.placements), len(self.instance.meetings))
        self.assertIn(ga.status, (SolverStatus.FEASIBLE, SolverStatus.UNKNOWN))

    def test_professor_specific_lec_lab_hours_and_long_straight_blocks(self) -> None:
        from app.solver.dto import resolve_meeting_hours_and_slots

        rooms = (
            RoomDTO(1, "Flexible Space", 35, "Research Building", frozenset(), frozenset(), "Innovation Hub"),
            RoomDTO(2, "Computer Laboratory", 40, "ICT Building", frozenset(), frozenset(), "ICT Lab 1"),
        )
        # Prof A teaches course 201 as 1L + 7Lab = 8h straight (max_consecutive=9h)
        # Prof B teaches course 201 as 2L + 2Lab = 4h straight (max_consecutive=6h), and course 202 as 2L + 4Lab = 6h straight
        faculty = (
            FacultyDTO(
                faculty_id=1,
                department_id=1,
                employment_status="FullTime",
                max_units=18.0,
                deloading_units=0.0,
                qualified_course_ids=frozenset({201}),
                hard_unavailable_slots=frozenset(),
                slot_disutilities={(0, 0): 0},
                full_name="Dr. Long Block",
                max_consecutive_hours=9,
                course_hour_overrides={201: (1.0, 7.0)},
            ),
            FacultyDTO(
                faculty_id=2,
                department_id=1,
                employment_status="FullTime",
                max_units=18.0,
                deloading_units=0.0,
                qualified_course_ids=frozenset({202}),
                hard_unavailable_slots=frozenset(),
                slot_disutilities={(1, 0): 0},
                full_name="Prof. Six Hour",
                max_consecutive_hours=6,
                course_hour_overrides={202: (2.0, 4.0)},
            ),
        )
        meetings = (
            MeetingRequirementDTO(
                1, 1, 201, (10,), 6, "Onsite", "Flexible Space", 30,
                units=3.0, course_code="IT 413", default_lecture_hours=1.0, default_lab_hours=2.0,
            ),
            MeetingRequirementDTO(
                2, 2, 202, (10,), 6, "Onsite", "Computer Laboratory", 30,
                units=3.0, course_code="IT 312", default_lecture_hours=2.0, default_lab_hours=3.0,
            ),
        )
        inst = InstanceDTO(
            term_id=1,
            timezone="Asia/Manila",
            input_hash="long-block-hash",
            policy_hash="policy-hash",
            slot_granularity_minutes=30,
            teaching_days=(0, 1, 2, 3, 4),
            slots_per_day=18,  # 08:00-17:00 = 9h
            meetings=meetings,
            faculty=faculty,
            rooms=rooms,
            soft_weights={"S02": 75, "S03": 60, "S04": 45, "S05": 30},
            allowed_start_slots=(0, 2, 4, 6, 10, 12, 14),
        )
        outcome = JointCPSATModelBuilder().solve(inst, time_limit_seconds=10.0, seed=42)
        self.assertIn(outcome.status, (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE))
        report = self.validator.validate_schedule(inst, outcome.placements)
        self.assertTrue(report.is_valid, report.violations)

        # Verify prof overrides actually drove 8h (16 slots) and 6h (12 slots) placements within 08:00-17:00
        fac_map = {f.faculty_id: f for f in faculty}
        m_map = {m.meeting_id: m for m in meetings}
        for p in outcome.placements:
            lh, labh, dur = resolve_meeting_hours_and_slots(m_map[p.meeting_id], fac_map[p.faculty_id], 30)
            assert p.start_slot is not None
            self.assertLessEqual(p.start_slot + dur, 18)
            if p.meeting_id == 1:
                self.assertEqual((lh, labh, dur), (1.0, 7.0, 16))  # 8h straight
            else:
                self.assertEqual((lh, labh, dur), (2.0, 4.0, 12))  # 6h straight

    def test_split_sessions_1h_and_1_5h_versus_full_2h_block(self) -> None:
        rooms = (
            RoomDTO(1, "Lecture Room", 45, "Academic Building", frozenset(), frozenset(), "ACAD 302"),
        )
        faculty = (
            FacultyDTO(
                faculty_id=1,
                department_id=1,
                employment_status="FullTime",
                max_units=18.0,
                deloading_units=0.0,
                qualified_course_ids=frozenset({301, 302, 303}),
                hard_unavailable_slots=frozenset(),
                slot_disutilities={},
                full_name="Dr. Split Tester",
                max_consecutive_hours=6,
            ),
            FacultyDTO(
                faculty_id=2,
                department_id=1,
                employment_status="FullTime",
                max_units=18.0,
                deloading_units=0.0,
                qualified_course_ids=frozenset({301, 302, 303}),
                hard_unavailable_slots=frozenset(),
                slot_disutilities={},
                full_name="Prof. Second Choice",
                max_consecutive_hours=6,
            ),
        )
        # Offering 1: 2h course split as 1h + 1h (2 x 2 slots)
        # Offering 2: 2h course as 1 full 2h block (1 x 4 slots)
        # Offering 3: 3h course split as 1.5h + 1.5h (2 x 3 slots)
        meetings = (
            MeetingRequirementDTO(
                10, 1, 301, (10,), 2, "Onsite", "Lecture Room", 35,
                units=1.0, course_code="PE 101", weekly_count=2, session_index=1, same_faculty_required=True,
            ),
            MeetingRequirementDTO(
                10002, 1, 301, (10,), 2, "Onsite", "Lecture Room", 35,
                units=1.0, course_code="PE 101", weekly_count=2, session_index=2, same_faculty_required=True,
            ),
            MeetingRequirementDTO(
                20, 2, 302, (11,), 4, "Onsite", "Lecture Room", 35,
                units=2.0, course_code="PE 102", weekly_count=1, session_index=1, same_faculty_required=True,
            ),
            MeetingRequirementDTO(
                30, 3, 303, (10,), 3, "Onsite", "Lecture Room", 35,
                units=1.5, course_code="GE 108", weekly_count=2, session_index=1, same_faculty_required=True,
            ),
            MeetingRequirementDTO(
                30002, 3, 303, (10,), 3, "Onsite", "Lecture Room", 35,
                units=1.5, course_code="GE 108", weekly_count=2, session_index=2, same_faculty_required=True,
            ),
        )
        inst = InstanceDTO(
            term_id=1,
            timezone="Asia/Manila",
            input_hash="split-test-hash",
            policy_hash="policy-hash",
            slot_granularity_minutes=30,
            teaching_days=(0, 1, 2, 3, 4),
            slots_per_day=18,
            meetings=meetings,
            faculty=faculty,
            rooms=rooms,
            soft_weights={"S02": 75, "S03": 60, "S04": 45, "S05": 30},
            allowed_start_slots=(0, 2, 4, 6, 10, 12, 14, 16),
        )
        outcome = JointCPSATModelBuilder().solve(inst, time_limit_seconds=10.0, seed=42)
        self.assertIn(outcome.status, (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE))
        report = self.validator.validate_schedule(inst, outcome.placements)
        self.assertTrue(report.is_valid, report.violations)

        by_mid = {p.meeting_id: p for p in outcome.placements}
        # 1h+1h split lands on two distinct days with the same professor
        self.assertNotEqual(by_mid[10].day_index, by_mid[10002].day_index)
        self.assertEqual(by_mid[10].faculty_id, by_mid[10002].faculty_id)
        # 1.5h+1.5h split lands on two distinct days with the same professor
        self.assertNotEqual(by_mid[30].day_index, by_mid[30002].day_index)
        self.assertEqual(by_mid[30].faculty_id, by_mid[30002].faculty_id)


if __name__ == "__main__":
    unittest.main()
