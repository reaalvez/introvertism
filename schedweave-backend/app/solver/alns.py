from dataclasses import dataclass, field
from enum import StrEnum

from app.solver.dto import InstanceDTO, SolveOutcome


class DestroyOperator(StrEnum):
    """Six destroy operators defined in PRD §10.3."""

    CONFLICT_PRESSURE = "conflict_pressure"
    FACULTY_OVERLOAD = "faculty_overload"
    ROOM_BOTTLENECK = "room_bottleneck"
    TEMPORAL_BLOCK = "temporal_block"
    RANDOM_DIVERSIFICATION = "random_diversification"
    DISRUPTION_ANCHORED = "disruption_anchored"


@dataclass(slots=True)
class ALNSConfig:
    """Reference adaptive controller parameters from PRD §10.3.1."""

    initial_weight: float = 1.0
    weight_floor: float = 0.1
    update_interval_iterations: int = 20
    decay_alpha: float = 0.8
    reward_global_best: int = 5
    reward_improving_current: int = 3
    reward_accepted_non_improving: int = 1
    reward_rejected: int = 0
    initial_destroy_fraction: float = 0.10
    min_destroy_fraction: float = 0.05
    max_destroy_fraction: float = 0.40
    acceptance_mode: str = "improving_only"
    enabled_operators: tuple[DestroyOperator, ...] = field(
        default_factory=lambda: tuple(DestroyOperator)
    )


class AdaptiveALNSImprover:
    """Adaptive Large Neighborhood Search post-optimization engine (PRD §7.5, §10.3).

    Guarantees a strictly monotonic immutable global-best feasible incumbent.
    """

    def __init__(self, config: ALNSConfig | None = None) -> None:
        self.config = config or ALNSConfig()

    def improve(
        self,
        instance: InstanceDTO,
        incumbent: SolveOutcome,
        *,
        remaining_time_seconds: float,
        seed: int = 42,
    ) -> SolveOutcome:
        raise NotImplementedError("Adaptive ALNS improver will be implemented in Phase 4.")
