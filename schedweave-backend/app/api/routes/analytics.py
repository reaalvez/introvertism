from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/analytics", tags=["Analytics & Visualizations"])


@router.get("/summary", response_model=MessageResponse, summary="Schedule quality, coverage, and fairness KPIs")
def get_analytics_summary() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/analytics/summary")


@router.get("/workload", response_model=MessageResponse, summary="Faculty workload distribution, MAD, and Gini fairness metrics")
def get_workload_analytics() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/analytics/workload")


@router.get("/room-utilization", response_model=MessageResponse, summary="Room utilization heatmap and percentages")
def get_room_utilization() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/analytics/room-utilization")


@router.get("/conflict-heatmap", response_model=MessageResponse, summary="Day x time conflict and soft-penalty heatmap")
def get_conflict_heatmap() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/analytics/conflict-heatmap")
