from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import SolverRunCreate, SolverRunRead

router = APIRouter(prefix="/solver-runs", tags=["Solver Runs & Generation"])


@router.post("", response_model=SolverRunRead, summary="Submit generate/ALNS/repair solver run (PRD §13)")
def create_solver_run(payload: SolverRunCreate) -> SolverRunRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/solver-runs")


@router.get("", response_model=list[SolverRunRead], summary="List solver runs")
def list_solver_runs() -> list[SolverRunRead]:
    raise NotImplementedDomainError("GET /api/v1/solver-runs")


@router.get("/{run_id}", response_model=SolverRunRead, summary="Get solver status, bounds, and metrics (PRD §13)")
def get_solver_run(run_id: int) -> SolverRunRead:
    _ = run_id
    raise NotImplementedDomainError("GET /api/v1/solver-runs/{run_id}")


@router.post("/{run_id}/cancel", response_model=MessageResponse, summary="Cancel active solver run safely (PRD §13)")
def cancel_solver_run(run_id: int) -> MessageResponse:
    _ = run_id
    raise NotImplementedDomainError("POST /api/v1/solver-runs/{run_id}/cancel")


@router.get("/{run_id}/metrics", response_model=MessageResponse, summary="Get solver objective trace and ALNS operator logs")
def get_solver_run_metrics(run_id: int) -> MessageResponse:
    _ = run_id
    raise NotImplementedDomainError("GET /api/v1/solver-runs/{run_id}/metrics")
