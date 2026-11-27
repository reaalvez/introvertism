from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=MessageResponse, summary="Term KPIs and solver status summary")
def get_dashboard_overview() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/dashboard/overview")


@router.get("/readiness", response_model=MessageResponse, summary="Term publication readiness checklist")
def get_readiness() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/dashboard/readiness")


@router.get("/activity", response_model=MessageResponse, summary="Recent audited scheduling activity")
def get_recent_activity() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/dashboard/activity")
