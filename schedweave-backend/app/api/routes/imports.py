from fastapi import APIRouter, File, UploadFile

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.operations import ImportCommitRequest, ImportPreviewResponse

router = APIRouter(prefix="/imports", tags=["Workbook Imports"])


@router.post("/preview", response_model=ImportPreviewResponse, summary="Dry-run Excel/CSV mapping and validation (PRD §13)")
async def preview_import(file: UploadFile = File(...)) -> ImportPreviewResponse:
    _ = file
    raise NotImplementedDomainError("POST /api/v1/imports/preview")


@router.post("/commit", response_model=MessageResponse, summary="Atomically commit validated import batch (PRD §13)")
def commit_import(payload: ImportCommitRequest) -> MessageResponse:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/imports/commit")
