from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.academic import TermCreate, TermRead
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/terms", tags=["Academic Terms"])


@router.get("", response_model=list[TermRead], summary="List academic terms")
def list_terms() -> list[TermRead]:
    raise NotImplementedDomainError("GET /api/v1/terms")


@router.post("", response_model=TermRead, summary="Create academic term and slot grid")
def create_term(payload: TermCreate) -> TermRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/terms")


@router.get("/{term_id}", response_model=TermRead, summary="Fetch term configuration")
def get_term(term_id: int) -> TermRead:
    _ = term_id
    raise NotImplementedDomainError("GET /api/v1/terms/{term_id}")


@router.get("/{term_id}/instances", response_model=MessageResponse, summary="List frozen input snapshots (PRD §13)")
def list_term_instances(term_id: int) -> MessageResponse:
    _ = term_id
    raise NotImplementedDomainError("GET /api/v1/terms/{term_id}/instances")


@router.post("/{term_id}/instances", response_model=MessageResponse, summary="Freeze canonical encrypted InstanceDTO snapshot")
def freeze_term_instance(term_id: int) -> MessageResponse:
    _ = term_id
    raise NotImplementedDomainError("POST /api/v1/terms/{term_id}/instances")
