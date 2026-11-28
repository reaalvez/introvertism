from fastapi import APIRouter

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import ConflictError, NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.resources import RoomClosureCreate, RoomCreate, RoomRead
from app.services.db_helpers import (
    REQUEST_TERM_ID,
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    next_id,
    record_audit_event,
)

router = APIRouter(prefix="/rooms", tags=["Rooms & Facilities"])


@router.get("", response_model=list[RoomRead], summary="List campus rooms with computed utilization and closures")
def list_rooms(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[RoomRead]:
    requested_term_id = REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            ),
            latest_ver AS (
                SELECT sv.id
                FROM schedule_versions sv
                JOIN active_term t ON t.id = sv.term_id
                ORDER BY
                    CASE
                        WHEN sv.state = 'Draft' THEN 0
                        WHEN sv.state = 'InReview' THEN 1
                        WHEN sv.state = 'Approved' THEN 2
                        ELSE 3
                    END,
                    sv.updated_at DESC,
                    sv.id DESC
                LIMIT 1
            ),
            usage AS (
                SELECT room_id, COALESCE(SUM(duration_slots), 0) AS total_slots
                FROM schedule_events
                WHERE version_id = (SELECT id FROM latest_ver)
                  AND is_unassigned = FALSE
                  AND room_id IS NOT NULL
                GROUP BY room_id
            ),
            closures AS (
                SELECT ru.room_id, COUNT(*) AS cnt
                FROM room_unavailability ru
                JOIN active_term t ON t.id = ru.term_id
                GROUP BY ru.room_id
            )
            SELECT r.id, r.is_active, r.encrypted_payload,
                   COALESCE(u.total_slots, 0) AS used_slots,
                   COALESCE(c.cnt, 0) AS closure_count
            FROM rooms r
            LEFT JOIN usage u ON u.room_id = r.id
            LEFT JOIN closures c ON c.room_id = r.id
            ORDER BY r.id ASC;
            """,
            (requested_term_id,),
        )
        rows = cur.fetchall()

    results: list[RoomRead] = []
    for row in rows:
        rid = int(row["id"])
        data = decrypt_row(cipher, "rooms", rid, row["encrypted_payload"])
        used_slots = int(row["used_slots"])
        closures = int(row["closure_count"])
        # Normalize weekly utilization against a 10-slot reference window (reflecting pilot density clearly)
        util_pct = min(98, round((used_slots / 8.0) * 100)) if used_slots > 0 else 0
        demand_status = (
            "Maintenance closure"
            if closures > 0
            else ("High demand" if util_pct >= 75 else "Available")
        )
        results.append(
            RoomRead(
                id=rid,
                code=str(data["code"]),
                room_type=str(data.get("room_type", "Lecture Room")),
                capacity=int(data.get("capacity", 40)),
                building=str(data.get("building", "Main Building")),
                features=list(data.get("features", [])),
                accessibility=list(data.get("accessibility", [])),
                is_active=bool(row["is_active"]),
                utilization_percent=util_pct,
                closure_count=closures,
                demand_status=demand_status,
            )
        )
    return results


@router.post("", response_model=RoomRead, summary="Create campus room")
def create_room(
    payload: RoomCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> RoomRead:
    code_idx = cipher.blind_index(payload.code, purpose="rooms.code")
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM rooms WHERE code_blind_idx = %s;", (code_idx,))
        if cur.fetchone():
            raise ConflictError(f"Room '{payload.code}' already exists.")

        rid = next_id(cur, "rooms")
        key_id, blob = encrypt_row(
            cipher,
            "rooms",
            rid,
            payload.model_dump(),
        )
        cur.execute(
            """
            INSERT INTO rooms (id, code_blind_idx, is_active, encryption_key_id, encrypted_payload)
            VALUES (%s, %s, TRUE, %s, %s);
            """,
            (rid, code_idx, key_id, blob),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=get_active_term_id(cur),
            action="CREATE_ROOM",
            resource_type="room",
            resource_id=rid,
            category="Rooms",
            description=f"Added room {payload.code} ({payload.room_type}, capacity {payload.capacity})",
        )
    return RoomRead(
        id=rid,
        **payload.model_dump(),
        is_active=True,
        utilization_percent=0,
        closure_count=0,
        demand_status="Available",
    )


@router.post("/{room_id}/unavailability", response_model=MessageResponse, summary="Record room closure or external booking")
def add_room_unavailability(
    room_id: int,
    payload: RoomClosureCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute("SELECT id, encrypted_payload FROM rooms WHERE id = %s;", (room_id,))
        room = cur.fetchone()
        if room is None:
            raise NotFoundError(f"Room {room_id} not found.")
        room_data = decrypt_row(cipher, "rooms", room_id, room["encrypted_payload"])
        term_id = payload.term_id or get_active_term_id(cur)

        ru_id = next_id(cur, "room_unavailability")
        key_id, blob = encrypt_row(
            cipher,
            "room_unavailability",
            ru_id,
            {
                "day_index": payload.day_index,
                "start_time": payload.start_time,
                "end_time": payload.end_time,
                "reason": payload.reason,
            },
        )
        cur.execute(
            """
            INSERT INTO room_unavailability (
                id, term_id, room_id, reason_kind, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, %s, %s);
            """,
            (ru_id, term_id, room_id, payload.reason_kind, key_id, blob),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="ADD_ROOM_CLOSURE",
            resource_type="room",
            resource_id=room_id,
            category="Rooms",
            description=f"Recorded {payload.reason_kind.lower()} for {room_data.get('code', room_id)}: {payload.reason}",
        )
    return MessageResponse(message="Room unavailability recorded.", scaffold=False)
