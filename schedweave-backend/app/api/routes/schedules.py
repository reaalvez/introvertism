from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import ScheduleEventRead, ScheduleOverrideRequest, WorkflowActionRequest

router = APIRouter(prefix="/schedules", tags=["Timetable Workspace & Publication"])


@router.get("/{version_id}", response_model=list[ScheduleEventRead], summary="View versioned timetable with filters (PRD §13)")
def get_schedule_version(version_id: int) -> list[ScheduleEventRead]:
    _ = version_id
    raise NotImplementedDomainError("GET /api/v1/schedules/{version_id}")


@router.post("/{version_id}/overrides", response_model=MessageResponse, summary="Validate and apply manual override with optimistic lock (PRD §13)")
def apply_schedule_override(version_id: int, payload: ScheduleOverrideRequest) -> MessageResponse:
    _ = (version_id, payload)
    raise NotImplementedDomainError("POST /api/v1/schedules/{version_id}/overrides")


@router.post("/{version_id}/submit-review", response_model=MessageResponse, summary="Advance draft schedule to review (PRD §13)")
def submit_schedule_review(version_id: int, payload: WorkflowActionRequest) -> MessageResponse:
    _ = (version_id, payload)
    raise NotImplementedDomainError("POST /api/v1/schedules/{version_id}/submit-review")


@router.post("/{version_id}/approve", response_model=MessageResponse, summary="Approve validated schedule (PRD §13)")
def approve_schedule(version_id: int, payload: WorkflowActionRequest) -> MessageResponse:
    _ = (version_id, payload)
    raise NotImplementedDomainError("POST /api/v1/schedules/{version_id}/approve")


@router.post("/{version_id}/publish", response_model=MessageResponse, summary="Atomically publish official term schedule (PRD §13)")
def publish_schedule(version_id: int, payload: WorkflowActionRequest) -> MessageResponse:
    _ = (version_id, payload)
    raise NotImplementedDomainError("POST /api/v1/schedules/{version_id}/publish")
