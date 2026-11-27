from dataclasses import dataclass

from app.solver.dto import InstanceDTO, SolverStatus


@dataclass(frozen=True, slots=True)
class ConflictCoreGroup:
    rule_key: str
    human_name: str
    detail: str
    evidence_kind: str  # PROVEN_CORE | PRECHECK_BOUND | HEURISTIC_PROBE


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


class InfeasibilityDiagnosticEngine:
    """Proof-aware infeasibility core extractor & relaxation advisor (PRD §7.7, §10.5).

    Never labels an UNKNOWN (time-limited) solve as proven INFEASIBLE.
    """

    def diagnose(
        self,
        instance: InstanceDTO,
        *,
        time_limit_seconds: int = 60,
    ) -> InfeasibilityDiagnosis:
        raise NotImplementedError("Assumption-core diagnostics will be implemented in Phase 3.")
