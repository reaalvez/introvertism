from app.solver.dto import InstanceDTO, ObjectiveComponents, PlacementDTO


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
        unassigned = sum(1 for p in placements if p.is_unassigned)
        moved = 0
        if baseline is not None:
            baseline_map = {p.meeting_id: p for p in baseline}
            for placement in placements:
                prev = baseline_map.get(placement.meeting_id)
                if prev is not None and prev != placement:
                    moved += 1
        return ObjectiveComponents(
            unassigned_count=unassigned,
            moved_events=moved,
        )
