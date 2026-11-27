from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.operations import AuditEventRead

router = APIRouter(tags=["Audit & Notifications"])


@router.get("/audit/events", response_model=list[AuditEventRead], summary="Query immutable hash-chained audit events")
def list_audit_events() -> list[AuditEventRead]:
    raise NotImplementedDomainError("GET /api/v1/audit/events")


@router.get("/notifications", response_model=MessageResponse, summary="List schedule change notifications for authenticated user")
def list_notifications() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/notifications")
