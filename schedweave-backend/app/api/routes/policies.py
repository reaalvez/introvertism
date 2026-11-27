from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.resources import PolicyCreate, PolicyRead

router = APIRouter(prefix="/policies", tags=["Constraints & Policies"])


@router.get("", response_model=list[PolicyRead], summary="List policy versions")
def list_policies() -> list[PolicyRead]:
    raise NotImplementedDomainError("GET /api/v1/policies")


@router.post("", response_model=PolicyRead, summary="Create versioned constraint policy snapshot")
def create_policy(payload: PolicyCreate) -> PolicyRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/policies")


@router.post("/{policy_id}/approve", response_model=MessageResponse, summary="Approve and lock immutable policy snapshot")
def approve_policy(policy_id: int) -> MessageResponse:
    _ = policy_id
    raise NotImplementedDomainError("POST /api/v1/policies/{policy_id}/approve")
