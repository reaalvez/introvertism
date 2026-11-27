from app.solver.dto import InstanceDTO, SolveOutcome


class PhasedCPSATBaseline:
    """Condition B: Sequential phased CP-SAT (time/room first, faculty second) (PRD §2, §16.2)."""

    BASELINE_VERSION = "phased-cpsat-v0.1.0"

    def solve(
        self,
        instance: InstanceDTO,
        *,
        time_limit_seconds: int = 300,
        seed: int = 42,
    ) -> SolveOutcome:
        raise NotImplementedError("Phased CP-SAT baseline will be implemented in Phase 4.")
