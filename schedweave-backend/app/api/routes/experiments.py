from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import ExperimentCreate

router = APIRouter(prefix="/experiments", tags=["Benchmark Lab & Experiments"])


@router.post("", response_model=MessageResponse, summary="Launch paired-seed benchmark experiment (Researcher-only, PRD §13)")
def create_experiment(payload: ExperimentCreate) -> MessageResponse:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/experiments")


@router.get("", response_model=MessageResponse, summary="List benchmark experiments and reproducibility records")
def list_experiments() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/experiments")


@router.get("/{experiment_id}/results", response_model=MessageResponse, summary="Get de-identified benchmark metrics across conditions A-G")
def get_experiment_results(experiment_id: int) -> MessageResponse:
    _ = experiment_id
    raise NotImplementedDomainError("GET /api/v1/experiments/{experiment_id}/results")
