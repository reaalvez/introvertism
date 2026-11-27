from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.crypto import EncryptionContext
from app.core.exceptions import NotImplementedDomainError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import ScheduleEventRead, ScheduleOverrideRequest, WorkflowActionRequest

router = APIRouter(prefix="/schedules", tags=["Timetable Workspace & Publication"])


def _fetch_events_for_version(version_id: int, conn: DbDep, cipher: CipherDep) -> list[ScheduleEventRead]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, version_id, offering_id, faculty_id, room_id,
                   day_index, is_pinned, is_unassigned, encrypted_payload
            FROM schedule_events
            WHERE version_id = %s
            ORDER BY day_index ASC, start_slot ASC, id ASC;
            """,
            (version_id,),
        )
        rows = cur.fetchall()

    events: list[ScheduleEventRead] = []
    for row in rows:
        ev_id = int(row["id"])
        data = cipher.decrypt_json(
            bytes(row["encrypted_payload"]),
            context=EncryptionContext(table="schedule_events", column="encrypted_payload", record_id=ev_id),
        )
        events.append(
            ScheduleEventRead(
                id=ev_id,
                version_id=int(row["version_id"]),
                offering_id=row.get("offering_id"),
                course_code=str(data.get("course_code", "")),
                title=str(data.get("title", "")),
                section=str(data.get("section", "")),
                faculty_id=row.get("faculty_id"),
                faculty_name=data.get("faculty_name"),
                room_id=row.get("room_id"),
                room_code=data.get("room_code"),
                day_index=row.get("day_index"),
                start_time=data.get("start_time"),
                end_time=data.get("end_time"),
                is_pinned=bool(row["is_pinned"]),
                is_unassigned=bool(row["is_unassigned"]),
                color=data.get("color", "blue"),
            )
        )
    return events


@router.get("/active", response_model=list[ScheduleEventRead], summary="View latest active-term timetable events")
def get_active_schedule(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[ScheduleEventRead]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT sv.id
            FROM schedule_versions sv
            JOIN terms t ON t.id = sv.term_id
            WHERE t.is_active = TRUE
            ORDER BY sv.created_at DESC, sv.id DESC
            LIMIT 1;
            """
        )
        ver = cur.fetchone()
    if ver is None:
        return []
    return _fetch_events_for_version(int(ver["id"]), conn, cipher)


@router.get("/{version_id}", response_model=list[ScheduleEventRead], summary="View versioned timetable with filters (PRD §13)")
def get_schedule_version(
    version_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[ScheduleEventRead]:
    return _fetch_events_for_version(version_id, conn, cipher)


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
