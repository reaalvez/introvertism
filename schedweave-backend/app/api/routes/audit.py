from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.operations import AuditEventRead
from app.services.db_helpers import decrypt_row

router = APIRouter(tags=["Audit & Notifications"])


@router.get("/audit/events", response_model=list[AuditEventRead], summary="Query immutable hash-chained audit events")
def list_audit_events(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    limit: int = 50,
) -> list[AuditEventRead]:
    safe_limit = max(1, min(limit, 200))
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, action, resource_type, resource_id, outcome,
                   old_hash, new_hash, encrypted_payload, created_at
            FROM audit_events
            ORDER BY created_at DESC, id DESC
            LIMIT %s;
            """,
            (safe_limit,),
        )
        rows = cur.fetchall()

    events: list[AuditEventRead] = []
    for row in rows:
        row_id = int(row["id"])
        data = decrypt_row(cipher, "audit_events", row_id, row["encrypted_payload"])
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


@router.get("/notifications", summary="List schedule change notifications for authenticated user")
def list_notifications(
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, schedule_version_id, channel, status, encrypted_payload, created_at, sent_at
            FROM notifications
            WHERE recipient_user_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 25;
            """,
            (principal.user_id,),
        )
        rows = cur.fetchall()

    items: list[dict[str, Any]] = []
    for row in rows:
        nid = int(row["id"])
        data = decrypt_row(cipher, "notifications", nid, row["encrypted_payload"])
        items.append(
            {
                "id": nid,
                "schedule_version_id": row.get("schedule_version_id"),
                "channel": str(row["channel"]),
                "status": str(row["status"]),
                "subject": str(data.get("subject", "Schedule update")),
                "body": str(data.get("body", "")),
                "created_at": row["created_at"].isoformat(),
            }
        )
    return items


@router.post("/notifications/{notification_id}/read", summary="Mark notification as read")
def mark_notification_read(
    notification_id: int,
    principal: CurrentPrincipalDep,
    conn: DbDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE notifications
            SET status = 'Read'
            WHERE id = %s AND recipient_user_id = %s
            RETURNING id, status;
            """,
            (notification_id, principal.user_id),
        )
        updated = cur.fetchone()
    if updated is None:
        raise NotFoundError(f"Notification {notification_id} not found.")
    return {"id": int(updated["id"]), "status": str(updated["status"])}
