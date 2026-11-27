from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.operations import ExportArtifactRead

router = APIRouter(prefix="/exports", tags=["Exports"])


@router.get("/{version_id}.xlsx", response_model=ExportArtifactRead, summary="Download deterministic official Excel workbook (PRD §13)")
def export_schedule_xlsx(version_id: int) -> ExportArtifactRead:
    _ = version_id
    raise NotImplementedDomainError("GET /api/v1/exports/{version_id}.xlsx")


@router.get("/experiments/{experiment_id}.csv", response_model=ExportArtifactRead, summary="Export benchmark experiment results as CSV (FR-EXP-X3)")
def export_experiment_csv(experiment_id: int) -> ExportArtifactRead:
    _ = experiment_id
    raise NotImplementedDomainError("GET /api/v1/exports/experiments/{experiment_id}.csv")
