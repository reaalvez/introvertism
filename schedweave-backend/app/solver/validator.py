from __future__ import annotations

from collections import defaultdict

from app.solver.dto import (
    InstanceDTO,
    MeetingRequirementDTO,
    PlacementDTO,
    ValidationReport,
    ValidationViolation,
    resolve_meeting_hours_and_slots,
)


def _intervals_overlap(start_a: int, dur_a: int, start_b: int, dur_b: int) -> bool:
    return start_a < (start_b + dur_b) and start_b < (start_a + dur_a)


class IndependentScheduleValidator:
    """Independent hard-constraint checker (PRD §9.2 H01-H10, §15, §20).

    Every candidate schedule produced by CP-SAT, ALNS, repair, baselines, or
    manual overrides MUST pass this validator before review or publication.
    Completely independent from the OR-Tools CP-SAT model formulation.
    """

    def run_presolve_sanity_checks(self, instance: InstanceDTO) -> list[ValidationViolation]:
        """Cheap capacity, qualification, load, and window prechecks (PRD FR-DIAG-5, §10.5)."""
        violations: list[ValidationViolation] = []
        valid_days = set(instance.teaching_days)
        valid_starts = set(instance.allowed_start_slots)

        if not valid_days or not valid_starts:
            violations.append(
                ValidationViolation(
                    rule_key="H07",
                    entity_type="term",
                    entity_id=instance.term_id,
                    message="Academic term has no permitted teaching days or start slots configured.",
                )
            )
            return violations

        room_supply_by_type: dict[str, int] = defaultdict(int)
        for room in instance.rooms:
            avail_slots = 0
            for d in valid_days:
                for s in valid_starts:
                    if (d, s) not in room.blocked_slots:
                        avail_slots += 1
            room_supply_by_type[room.room_type] += avail_slots

        room_demand_by_type: dict[str, int] = defaultdict(int)
        total_required_units = 0.0

        for meeting in instance.meetings:
            total_required_units += meeting.units
            qualified = [f for f in instance.faculty if meeting.course_id in f.qualified_course_ids]
            if not qualified:
                violations.append(
                    ValidationViolation(
                        rule_key="H06",
                        entity_type="meeting",
                        entity_id=meeting.meeting_id,
                        message=(
                            f"No qualified faculty available for course {meeting.course_code or meeting.course_id}."
                        ),
                    )
                )

            if meeting.modality != "Online":
                suitable_rooms = [
                    r
                    for r in instance.rooms
                    if r.capacity >= meeting.expected_size
                    and (meeting.required_room_type is None or r.room_type == meeting.required_room_type)
                ]
                if not suitable_rooms:
                    violations.append(
                        ValidationViolation(
                            rule_key="H05",
                            entity_type="meeting",
                            entity_id=meeting.meeting_id,
                            message=(
                                f"No suitable room found for {meeting.course_code or meeting.meeting_id} "
                                f"(required_type={meeting.required_room_type}, expected_size={meeting.expected_size})."
                            ),
                        )
                    )
                elif meeting.required_room_type:
                    room_demand_by_type[meeting.required_room_type] += 1

        # Aggregate room-type pigeonhole check
        for rtype, demand_cnt in room_demand_by_type.items():
            supply_cnt = room_supply_by_type.get(rtype, 0)
            if demand_cnt > supply_cnt:
                violations.append(
                    ValidationViolation(
                        rule_key="H05",
                        entity_type="room_type",
                        entity_id=rtype,
                        message=(
                            f"Room type '{rtype}' requires {demand_cnt} session slots but only "
                            f"{supply_cnt} unblocked compatible slots exist."
                        ),
                    )
                )

        # Aggregate faculty teaching capacity check
        total_faculty_capacity = sum(max(0.0, f.max_units - f.deloading_units) for f in instance.faculty)
        if total_required_units > total_faculty_capacity + 1e-6:
            violations.append(
                ValidationViolation(
                    rule_key="H06",
                    entity_type="term",
                    entity_id=instance.term_id,
                    message=(
                        f"Total required teaching load ({total_required_units:.1f} units) exceeds "
                        f"available faculty capacity ({total_faculty_capacity:.1f} units)."
                    ),
                )
            )

        return violations

    def validate_schedule(
        self,
        instance: InstanceDTO,
        placements: tuple[PlacementDTO, ...],
        *,
        allow_partial: bool = False,
    ) -> ValidationReport:
        """Independently validate H01-H10 on a candidate schedule."""
        violations: list[ValidationViolation] = []
        meetings_by_id = {m.meeting_id: m for m in instance.meetings}
        faculty_by_id = {f.faculty_id: f for f in instance.faculty}
        rooms_by_id = {r.room_id: r for r in instance.rooms}
        valid_days = set(instance.teaching_days)
        valid_starts = set(instance.allowed_start_slots)

        # H10: Uniqueness per meeting_id (no duplicate placements for same logical meeting)
        seen_meetings: set[int] = set()
        by_meeting: dict[int, PlacementDTO] = {}
        for p in placements:
            if p.meeting_id in seen_meetings:
                violations.append(
                    ValidationViolation(
                        rule_key="H10",
                        entity_type="meeting",
                        entity_id=p.meeting_id,
                        message=f"Duplicate placement recorded for meeting {p.meeting_id}.",
                    )
                )
            seen_meetings.add(p.meeting_id)
            by_meeting[p.meeting_id] = p

        # Track intervals for H02 (room), H03 (faculty), H04 (section) and loads for H06
        room_intervals: dict[tuple[int, int], list[tuple[int, int, int]]] = defaultdict(list)
        faculty_intervals: dict[tuple[int, int], list[tuple[int, int, int]]] = defaultdict(list)
        section_intervals: dict[tuple[int, int], list[tuple[int, int, int]]] = defaultdict(list)
        faculty_units: dict[int, float] = defaultdict(float)

        for meeting in instance.meetings:
            placement = by_meeting.get(meeting.meeting_id)
            # H01: Mandatory meeting assignment
            if placement is None or placement.is_unassigned:
                if meeting.is_mandatory and not allow_partial:
                    violations.append(
                        ValidationViolation(
                            rule_key="H01",
                            entity_type="meeting",
                            entity_id=meeting.meeting_id,
                            message=f"Mandatory meeting {meeting.course_code or meeting.meeting_id} is unassigned.",
                        )
                    )
                continue

            day = placement.day_index
            start = placement.start_slot
            fac_for_dur = faculty_by_id.get(placement.faculty_id) if placement.faculty_id is not None else None
            _lh, _labh, dur = resolve_meeting_hours_and_slots(
                meeting, fac_for_dur, instance.slot_granularity_minutes
            )

            # H07: Permitted teaching windows
            if day is None or start is None or day not in valid_days or start not in valid_starts:
                violations.append(
                    ValidationViolation(
                        rule_key="H07",
                        entity_type="meeting",
                        entity_id=meeting.meeting_id,
                        message=f"Meeting {meeting.meeting_id} placed outside permitted teaching windows (day={day}, start={start}).",
                    )
                )
                continue
            if start + dur > instance.slots_per_day:
                violations.append(
                    ValidationViolation(
                        rule_key="H07",
                        entity_type="meeting",
                        entity_id=meeting.meeting_id,
                        message=f"Meeting {meeting.meeting_id} extends past campus operating hours (end slot {start + dur} > {instance.slots_per_day}).",
                    )
                )

            # H08: Locked / pinned institutional events
            if meeting.is_pinned and meeting.pinned_placement is not None:
                p_day, p_start, p_room, p_fac = meeting.pinned_placement
                if (
                    day != p_day
                    or start != p_start
                    or (p_room is not None and placement.room_id != p_room)
                    or (p_fac is not None and placement.faculty_id != p_fac)
                ):
                    violations.append(
                        ValidationViolation(
                            rule_key="H08",
                            entity_type="meeting",
                            entity_id=meeting.meeting_id,
                            message=f"Pinned meeting {meeting.meeting_id} moved from locked placement.",
                        )
                    )

            # H05 & H02: Room suitability, blocks, and overlap
            if meeting.modality != "Online":
                room = rooms_by_id.get(placement.room_id) if placement.room_id is not None else None
                if room is None:
                    violations.append(
                        ValidationViolation(
                            rule_key="H05",
                            entity_type="meeting",
                            entity_id=meeting.meeting_id,
                            message=f"Onsite meeting {meeting.meeting_id} has no valid assigned room.",
                        )
                    )
                else:
                    if room.capacity < meeting.expected_size:
                        violations.append(
                            ValidationViolation(
                                rule_key="H05",
                                entity_type="room",
                                entity_id=room.room_id,
                                message=f"Room {room.code or room.room_id} capacity ({room.capacity}) < section size ({meeting.expected_size}).",
                            )
                        )
                    if meeting.required_room_type and room.room_type != meeting.required_room_type:
                        violations.append(
                            ValidationViolation(
                                rule_key="H05",
                                entity_type="room",
                                entity_id=room.room_id,
                                message=f"Room {room.code or room.room_id} type '{room.room_type}' does not match required '{meeting.required_room_type}'.",
                            )
                        )
                    if any((day, s) in room.blocked_slots for s in range(start, start + dur)):
                        violations.append(
                            ValidationViolation(
                                rule_key="H08",
                                entity_type="room",
                                entity_id=room.room_id,
                                message=f"Room {room.code or room.room_id} is closed/blocked at day={day}, slot={start}.",
                            )
                        )
                    for prev_start, prev_dur, prev_mid in room_intervals[(room.room_id, day)]:
                        if _intervals_overlap(start, dur, prev_start, prev_dur):
                            violations.append(
                                ValidationViolation(
                                    rule_key="H02",
                                    entity_type="room",
                                    entity_id=room.room_id,
                                    message=f"Room {room.code or room.room_id} overlap between meetings {prev_mid} and {meeting.meeting_id} on day {day}.",
                                )
                            )
                    room_intervals[(room.room_id, day)].append((start, dur, meeting.meeting_id))

            # H06 & H03: Faculty qualification, unavailability, overlap, and load
            fac = faculty_by_id.get(placement.faculty_id) if placement.faculty_id is not None else None
            if fac is None:
                violations.append(
                    ValidationViolation(
                        rule_key="H06",
                        entity_type="meeting",
                        entity_id=meeting.meeting_id,
                        message=f"Meeting {meeting.meeting_id} has no valid assigned faculty.",
                    )
                )
            else:
                if meeting.course_id not in fac.qualified_course_ids:
                    violations.append(
                        ValidationViolation(
                            rule_key="H06",
                            entity_type="faculty",
                            entity_id=fac.faculty_id,
                            message=f"Faculty {fac.full_name or fac.faculty_id} is not qualified for course {meeting.course_code or meeting.course_id}.",
                        )
                    )
                if any((day, s) in fac.hard_unavailable_slots for s in range(start, start + dur)):
                    violations.append(
                        ValidationViolation(
                            rule_key="H03",
                            entity_type="faculty",
                            entity_id=fac.faculty_id,
                            message=f"Faculty {fac.full_name or fac.faculty_id} assigned during hard-unavailable slot (day={day}, slot={start}).",
                        )
                    )
                for prev_start, prev_dur, prev_mid in faculty_intervals[(fac.faculty_id, day)]:
                    if _intervals_overlap(start, dur, prev_start, prev_dur):
                        violations.append(
                            ValidationViolation(
                                rule_key="H03",
                                entity_type="faculty",
                                entity_id=fac.faculty_id,
                                message=f"Faculty {fac.full_name or fac.faculty_id} double-booked for meetings {prev_mid} and {meeting.meeting_id} on day {day}.",
                            )
                        )
                faculty_intervals[(fac.faculty_id, day)].append((start, dur, meeting.meeting_id))
                faculty_units[fac.faculty_id] += meeting.units

            # H04: Section cohort conflict
            for sec_id in meeting.section_ids:
                for prev_start, prev_dur, prev_mid in section_intervals[(sec_id, day)]:
                    if _intervals_overlap(start, dur, prev_start, prev_dur):
                        violations.append(
                            ValidationViolation(
                                rule_key="H04",
                                entity_type="section",
                                entity_id=sec_id,
                                message=f"Section {sec_id} has overlapping meetings {prev_mid} and {meeting.meeting_id} on day {day}.",
                            )
                        )
                section_intervals[(sec_id, day)].append((start, dur, meeting.meeting_id))

        # H06 load-limit & max-consecutive-hours verification across all faculty
        for fac_id, assigned_u in faculty_units.items():
            fac = faculty_by_id[fac_id]
            cap = max(0.0, fac.max_units - fac.deloading_units)
            if assigned_u > cap + 1e-6:
                violations.append(
                    ValidationViolation(
                        rule_key="H06",
                        entity_type="faculty",
                        entity_id=fac_id,
                        message=f"Faculty {fac.full_name or fac_id} assigned {assigned_u:.1f} units > max load {cap:.1f}.",
                    )
                )

        for (fac_id, day), ivs in faculty_intervals.items():
            fac = faculty_by_id[fac_id]
            max_consec_slots = max(2, fac.max_consecutive_hours * 2)
            if max_consec_slots >= instance.slots_per_day:
                continue
            occupied_slots = sorted({s for st, dr, _mid in ivs for s in range(st, st + dr)})
            run_len = 0
            prev_s: int | None = None
            max_run = 0
            for s_idx in occupied_slots:
                if prev_s is not None and s_idx == prev_s + 1:
                    run_len += 1
                else:
                    run_len = 1
                prev_s = s_idx
                if run_len > max_run:
                    max_run = run_len
            if max_run > max_consec_slots:
                violations.append(
                    ValidationViolation(
                        rule_key="H06",
                        entity_type="faculty",
                        entity_id=fac_id,
                        message=(
                            f"Faculty {fac.full_name or fac_id} exceeds max consecutive hours "
                            f"({max_run / 2:.1f}h > {fac.max_consecutive_hours}h) on day {day}."
                        ),
                    )
                )

        # H09: Split sessions of the same offering must land on distinct days and share the same professor
        by_offering: dict[int, list[tuple[MeetingRequirementDTO, PlacementDTO]]] = defaultdict(list)
        for meeting in instance.meetings:
            pl = by_meeting.get(meeting.meeting_id)
            if pl is not None and not pl.is_unassigned:
                by_offering[meeting.offering_id].append((meeting, pl))

        for off_id, pairs in by_offering.items():
            if len(pairs) <= 1:
                continue
            if len(instance.teaching_days) >= len(pairs):
                seen_days: set[int] = set()
                for m, pl in pairs:
                    if pl.day_index is not None:
                        if pl.day_index in seen_days:
                            violations.append(
                                ValidationViolation(
                                    rule_key="H09",
                                    entity_type="offering",
                                    entity_id=off_id,
                                    message=f"Split sessions for {m.course_code or off_id} scheduled on the same day ({pl.day_index}).",
                                )
                            )
                        seen_days.add(pl.day_index)
            coupled_facs = {pl.faculty_id for m, pl in pairs if m.same_faculty_required and pl.faculty_id is not None}
            if len(coupled_facs) > 1:
                violations.append(
                    ValidationViolation(
                        rule_key="H09",
                        entity_type="offering",
                        entity_id=off_id,
                        message=f"Split sessions for offering {off_id} assigned to different faculty members.",
                    )
                )

        # Ignore unknown meeting ids cleanly if any exist
        _ = meetings_by_id
        return ValidationReport(
            is_valid=len(violations) == 0,
            hard_conflict_count=len(violations),
            violations=tuple(violations),
        )
