from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import DisruptionCreate, RepairDiffItemRead, RepairRunCreate

router = APIRouter(tags=["Disruptions & Minimal-Change Repair"])


@router.post("/disruptions", response_model=MessageResponse, summary="Report room closure, faculty absence, or section change (PRD §13)")
def create_disruption(payload: DisruptionCreate) -> MessageResponse:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/disruptions")


@router.get("/disruptions", response_model=MessageResponse, summary="List declared disruptions")
def list_disruptions() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/disruptions")


@router.post("/repairs", response_model=MessageResponse, summary="Launch minimal-change repair run (PRD §13)")
def create_repair_run(payload: RepairRunCreate) -> MessageResponse:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/repairs")


@router.get("/repairs/{run_id}/diff", response_model=list[RepairDiffItemRead], summary="Inspect before/after repair diff and movement metrics (PRD §13)")
def get_repair_diff(run_id: int) -> list[RepairDiffItemRead]:
    _ = run_id
    raise NotImplementedDomainError("GET /api/v1/repairs/{run_id}/diff")
