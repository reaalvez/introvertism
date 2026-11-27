from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import CandidateRelaxationRead, ConflictRuleGroupRead

router = APIRouter(prefix="/diagnostics", tags=["Infeasibility Diagnostics"])


@router.post("/precheck/{term_id}", response_model=list[ConflictRuleGroupRead], summary="Run pre-solve capacity and qualification sanity checks")
def run_precheck(term_id: int) -> list[ConflictRuleGroupRead]:
    _ = term_id
    raise NotImplementedDomainError("POST /api/v1/diagnostics/precheck/{term_id}")


@router.get("/{term_id}/conflicts", response_model=list[ConflictRuleGroupRead], summary="Get proof-aware conflicting constraint groups")
def get_conflict_groups(term_id: int) -> list[ConflictRuleGroupRead]:
    _ = term_id
    raise NotImplementedDomainError("GET /api/v1/diagnostics/{term_id}/conflicts")


@router.get("/{term_id}/relaxations", response_model=list[CandidateRelaxationRead], summary="Get ranked candidate relaxations")
def get_candidate_relaxations(term_id: int) -> list[CandidateRelaxationRead]:
    _ = term_id
    raise NotImplementedDomainError("GET /api/v1/diagnostics/{term_id}/relaxations")


@router.post("/{term_id}/diagnose", response_model=MessageResponse, summary="Queue assumption-core infeasibility diagnosis")
def launch_diagnosis(term_id: int) -> MessageResponse:
    _ = term_id
    raise NotImplementedDomainError("POST /api/v1/diagnostics/{term_id}/diagnose")
