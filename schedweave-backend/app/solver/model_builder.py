from app.solver.dto import InstanceDTO, PlacementDTO, SolveOutcome


class JointCPSATModelBuilder:
    """Joint CP-SAT formulation deciding time, room, and faculty simultaneously (PRD §10.1-10.2).

    Will integrate Google OR-Tools CP-SAT with:
    - static domain/eligibility pruning,
    - exact NoOverlap/AtMostOne constraints (H01-H10),
    - optional warm-start solution hints (FR-GEN-4),
    - deterministic seeds and bounded wall-clock budgets.
    """

    MODEL_VERSION = "joint-v0.8.2"

    def solve(
        self,
        instance: InstanceDTO,
        *,
        time_limit_seconds: int = 300,
        seed: int = 42,
        num_workers: int = 8,
        hints: tuple[PlacementDTO, ...] | None = None,
    ) -> SolveOutcome:
        raise NotImplementedError("Joint CP-SAT solver engine will be implemented in Phase 2.")
