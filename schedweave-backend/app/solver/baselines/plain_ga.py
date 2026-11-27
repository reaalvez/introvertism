from app.solver.dto import InstanceDTO, SolveOutcome


class PlainGeneticAlgorithmBaseline:
    """Condition C: Constraint-aware plain genetic algorithm baseline (PRD §2, §16.2)."""

    BASELINE_VERSION = "plain-ga-v0.1.0"

    def solve(
        self,
        instance: InstanceDTO,
        *,
        time_limit_seconds: int = 300,
        seed: int = 42,
    ) -> SolveOutcome:
        raise NotImplementedError("Plain GA baseline will be implemented in Phase 4.")
