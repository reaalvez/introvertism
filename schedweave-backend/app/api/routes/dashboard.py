from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.crypto import EncryptionContext
from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.operations import AuditEventRead

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=MessageResponse, summary="Term KPIs and solver status summary")
def get_dashboard_overview() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/dashboard/overview")


@router.get("/readiness", response_model=MessageResponse, summary="Term publication readiness checklist")
def get_readiness() -> MessageResponse:
    raise NotImplementedDomainError("GET /api/v1/dashboard/readiness")


@router.get("/activity", response_model=list[AuditEventRead], summary="Recent decrypted audited scheduling activity")
def get_recent_activity(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[AuditEventRead]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, action, resource_type, resource_id, outcome,
                   old_hash, new_hash, encrypted_payload, created_at
            FROM audit_events
            ORDER BY created_at DESC, id DESC
            LIMIT 20;
            """
        )
        rows = cur.fetchall()

    events: list[AuditEventRead] = []
    for row in rows:
        row_id = int(row["id"])
        data = cipher.decrypt_json(
            bytes(row["encrypted_payload"]),
            context=EncryptionContext(table="audit_events", column="encrypted_payload", record_id=row_id),
        )
        events.append(
            AuditEventRead(
                id=row_id,
                action=str(row["action"]),
                resource_type=str(row["resource_type"]),
                resource_id=str(row["resource_id"]),
                outcome=row["outcome"],
                actor_name=str(data.get("actor_name", "System")),
                actor_initials=str(data.get("actor_initials", "SW")),
                category=str(data.get("category", "System")),
                description=str(data.get("description", "")),
                old_hash=row.get("old_hash"),
                new_hash=row.get("new_hash"),
                created_at=row["created_at"].isoformat(),
            )
        )
    return events
