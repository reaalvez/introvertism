from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.resources import FacultyCreate, FacultyPreferenceUpdate, FacultyRead

router = APIRouter(prefix="/faculty", tags=["Faculty & Qualifications"])


@router.get("", response_model=list[FacultyRead], summary="List faculty members")
def list_faculty() -> list[FacultyRead]:
    raise NotImplementedDomainError("GET /api/v1/faculty")


@router.post("", response_model=FacultyRead, summary="Create faculty member (encrypted at rest)")
def create_faculty(payload: FacultyCreate) -> FacultyRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/faculty")


@router.put("/{faculty_id}/qualifications", response_model=MessageResponse, summary="Update course-faculty qualification matrix")
def update_qualifications(faculty_id: int, course_ids: list[int]) -> MessageResponse:
    _ = (faculty_id, course_ids)
    raise NotImplementedDomainError("PUT /api/v1/faculty/{faculty_id}/qualifications")


@router.put("/{faculty_id}/preferences", response_model=MessageResponse, summary="Update faculty hard unavailability and ranked preferences")
def update_faculty_preferences(faculty_id: int, payload: FacultyPreferenceUpdate) -> MessageResponse:
    _ = (faculty_id, payload)
    raise NotImplementedDomainError("PUT /api/v1/faculty/{faculty_id}/preferences")
