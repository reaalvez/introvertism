from fastapi import APIRouter

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import ConflictError, NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.resources import RoomClosureCreate, RoomCreate, RoomRead
from app.services.db_helpers import (
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    get_latest_version_row,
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
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        version_row = get_latest_version_row(cur, term_id)
        version_id = int(version_row["id"]) if version_row else None

        usage_slots_map: dict[int, int] = {}
        if version_id is not None:
            cur.execute(
                """
                SELECT room_id, COALESCE(SUM(duration_slots), 0) AS total_slots
                FROM schedule_events
                WHERE version_id = %s AND is_unassigned = FALSE AND room_id IS NOT NULL
                GROUP BY room_id;
                """,
                (version_id,),
            )
            for row in cur.fetchall():
                usage_slots_map[int(row["room_id"])] = int(row["total_slots"])

        cur.execute(
            """
            SELECT room_id, COUNT(*) AS cnt
            FROM room_unavailability
            WHERE term_id = %s
            GROUP BY room_id;
            """,
            (term_id,),
        )
        closures_map = {int(r["room_id"]): int(r["cnt"]) for r in cur.fetchall()}

        cur.execute("SELECT id, is_active, encrypted_payload FROM rooms ORDER BY id ASC;")
        rows = cur.fetchall()

    results: list[RoomRead] = []
    for row in rows:
        rid = int(row["id"])
        data = decrypt_row(cipher, "rooms", rid, row["encrypted_payload"])
        used_slots = usage_slots_map.get(rid, 0)
        closures = closures_map.get(rid, 0)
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
