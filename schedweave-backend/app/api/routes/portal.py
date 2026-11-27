from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.resources import FacultyChangeRequestCreate, FacultyPreferenceUpdate

router = APIRouter(prefix="/portal", tags=["Faculty Self-Service Portal"])


@router.get("/schedule", response_model=MessageResponse, summary="View authenticated faculty member's own published schedule")
def get_my_schedule() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/portal/schedule")


@router.get("/workload", response_model=MessageResponse, summary="View personal workload vs fair-share cohort average")
def get_my_workload() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/portal/workload")


@router.get("/preferences", response_model=MessageResponse, summary="Fetch authenticated faculty member's encrypted preferences")
def get_my_preferences() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/portal/preferences")


@router.put("/preferences", response_model=MessageResponse, summary="Submit faculty availability and ranked preferences")
def update_my_preferences(payload: FacultyPreferenceUpdate) -> MessageResponse:
    _ = payload
    raise NotImplementedDomainError("PUT /api/v1/portal/preferences")


@router.post("/requests", response_model=MessageResponse, summary="Submit schedule change request to scheduling administrator")
def create_change_request(payload: FacultyChangeRequestCreate) -> MessageResponse:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/portal/requests")
