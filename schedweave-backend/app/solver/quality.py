from __future__ import annotations

from collections import defaultdict
from statistics import mean

from app.solver.dto import InstanceDTO, ObjectiveComponents, PlacementDTO, resolve_meeting_hours_and_slots


class ScheduleQualityEvaluator:
    """Computes normalized lexicographic objective components (PRD §9.3, §16.3).

    Lexicographic priority order:
      1. Minimize mandatory unassigned requirements
      2. Minimize authorized relaxable institutional violations
      3. Minimize changed sessions (repair mode only)
      4. Minimize normalized soft penalties (preferences, fairness, gaps, room use, student load)
    """

    def evaluate(
        self,
        instance: InstanceDTO,
        placements: tuple[PlacementDTO, ...],
        *,
        baseline: tuple[PlacementDTO, ...] | None = None,
    ) -> ObjectiveComponents:
        meetings_by_id = {m.meeting_id: m for m in instance.meetings}
        faculty_by_id = {f.faculty_id: f for f in instance.faculty}
        rooms_by_id = {r.room_id: r for r in instance.rooms}

        w_pref = float(instance.soft_weights.get("S02", 75)) / 50.0
        w_gap = float(instance.soft_weights.get("S04", 45)) / 50.0
        w_room = float(instance.soft_weights.get("S05", 30)) / 50.0
        w_fair = float(instance.soft_weights.get("S03", 60)) / 50.0

        unassigned = 0
        moved = 0
        baseline_map = {p.meeting_id: p for p in baseline} if baseline is not None else {}

        pref_penalty = 0.0
        room_waste_penalty = 0.0

        faculty_units: dict[int, float] = {f.faculty_id: 0.0 for f in instance.faculty}
        faculty_day_events: dict[tuple[int, int], list[tuple[int, int, str]]] = defaultdict(list)
        section_day_events: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)

        for p in placements:
            meeting = meetings_by_id.get(p.meeting_id)
            if meeting is None:
                continue

            if baseline is not None:
                prev = baseline_map.get(p.meeting_id)
                if prev is not None and (
                    prev.day_index != p.day_index
                    or prev.start_slot != p.start_slot
                    or prev.room_id != p.room_id
                    or prev.faculty_id != p.faculty_id
                    or prev.is_unassigned != p.is_unassigned
                ):
                    moved += 1

            if p.is_unassigned or p.day_index is None or p.start_slot is None:
                if meeting.is_mandatory:
                    unassigned += 1
                continue

            day = p.day_index
            start = p.start_slot
            fac_for_dur = faculty_by_id.get(p.faculty_id) if p.faculty_id is not None else None
            _lh, _labh, dur = resolve_meeting_hours_and_slots(
                meeting, fac_for_dur, instance.slot_granularity_minutes
            )
            building = ""

            if p.room_id is not None and p.room_id in rooms_by_id:
                room = rooms_by_id[p.room_id]
                building = room.building
                excess_seats = max(0, room.capacity - meeting.expected_size)
                room_waste_penalty += (excess_seats * 0.4) * w_room

            if p.faculty_id is not None and p.faculty_id in faculty_by_id:
                fac = faculty_by_id[p.faculty_id]
                faculty_units[fac.faculty_id] += meeting.units
                disutil = fac.slot_disutilities.get((day, start), 4)
                pref_penalty += disutil * 8.0 * w_pref
                faculty_day_events[(fac.faculty_id, day)].append((start, start + dur, building))

            for sec_id in meeting.section_ids:
                section_day_events[(sec_id, day)].append((start, start + dur))

        # S04: Idle-time gaps (> 90 min = > 3 half-hour slots) & S05: Building switches
        gap_penalty = 0.0
        building_move_penalty = 0.0

        for events in faculty_day_events.values():
            if len(events) < 2:
                continue
            events.sort(key=lambda x: x[0])
            for i in range(1, len(events)):
                prev_end, prev_bldg = events[i - 1][1], events[i - 1][2]
                curr_start, curr_bldg = events[i][0], events[i][2]
                idle_slots = max(0, curr_start - prev_end)
                if idle_slots > 3:
                    gap_penalty += (idle_slots - 3) * 14.0 * w_gap
                if prev_bldg and curr_bldg and prev_bldg != curr_bldg:
                    building_move_penalty += 22.0 * w_room

        student_load_penalty = 0.0
        section_daily_counts: dict[int, list[int]] = defaultdict(list)
        for (sec_id, _day), events in section_day_events.items():
            section_daily_counts[sec_id].append(len(events))
            if len(events) >= 2:
                events.sort(key=lambda x: x[0])
                for i in range(1, len(events)):
                    idle_slots = max(0, events[i][0] - events[i - 1][1])
                    if idle_slots > 3:
                        gap_penalty += (idle_slots - 3) * 10.0 * w_gap
            if len(events) > 3:
                student_load_penalty += (len(events) - 3) * 18.0

        # S03: Faculty workload fairness (MAD of utilization ratios across faculty)
        ratios = [
            faculty_units[f.faculty_id] / max(1.0, f.max_units - f.deloading_units)
            for f in instance.faculty
        ]
        fairness_penalty = 0.0
        if len(ratios) > 1:
            avg_ratio = mean(ratios)
            mad = mean(abs(r - avg_ratio) for r in ratios)
            fairness_penalty = mad * 240.0 * w_fair

        return ObjectiveComponents(
            unassigned_count=unassigned,
            relaxable_violations=0,
            moved_events=moved,
            faculty_preference_penalty=round(pref_penalty, 2),
            fairness_penalty=round(fairness_penalty, 2),
            gap_penalty=round(gap_penalty, 2),
            room_use_penalty=round(room_waste_penalty + building_move_penalty, 2),
            student_load_penalty=round(student_load_penalty, 2),
        )
