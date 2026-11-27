from app.solver.dto import InstanceDTO, PlacementDTO, ValidationReport, ValidationViolation


class IndependentScheduleValidator:
    """Independent hard-constraint checker (PRD §9.2 H01-H10, §15, §20).

    Every candidate schedule produced by CP-SAT, ALNS, repair, baselines, or
    manual overrides MUST pass this validator before review or publication.
    """

    def run_presolve_sanity_checks(self, instance: InstanceDTO) -> list[ValidationViolation]:
        """Cheap capacity and qualification prechecks (PRD FR-DIAG-5, §10.5)."""
        violations: list[ValidationViolation] = []
        for meeting in instance.meetings:
            qualified = [f for f in instance.faculty if meeting.course_id in f.qualified_course_ids]
            if not qualified:
                violations.append(
                    ValidationViolation(
                        rule_key="H06",
                        entity_type="meeting",
                        entity_id=meeting.meeting_id,
                        message=f"No qualified faculty available for course_id={meeting.course_id}.",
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
                                f"No suitable room found (required_type={meeting.required_room_type}, "
                                f"expected_size={meeting.expected_size})."
                            ),
                        )
                    )
        return violations

    def validate_schedule(
        self,
        instance: InstanceDTO,
        placements: tuple[PlacementDTO, ...],
    ) -> ValidationReport:
        """Validate H01-H10 independently from the solver model."""
        # Full H01-H10 interval overlap, load-cap, availability, and coupling checks
        # will be implemented in Phase 2 (PRD §19).
        violations: list[ValidationViolation] = []
        by_meeting = {p.meeting_id: p for p in placements}

        for meeting in instance.meetings:
            placement = by_meeting.get(meeting.meeting_id)
            if placement is None:
                violations.append(
                    ValidationViolation(
                        rule_key="H01",
                        entity_type="meeting",
                        entity_id=meeting.meeting_id,
                        message="Mandatory meeting missing from candidate placement set.",
                    )
                )

        return ValidationReport(
            is_valid=len(violations) == 0,
            hard_conflict_count=len(violations),
            violations=tuple(violations),
        )
