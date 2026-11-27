from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter

from app.api.deps import AdminOnlyDep, AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import ConflictError, NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import ScheduleEventRead, ScheduleOverrideRequest, WorkflowActionRequest
from app.services.db_helpers import (
    DAY_NAMES,
    decrypt_row,
    encrypt_row,
    end_time_from_start,
    get_active_term_row,
    get_latest_version_row,
    next_id,
    record_audit_event,
    time_from_slot,
)
from app.solver.db_loader import load_term_instance, load_version_placements
from app.solver.dto import PlacementDTO, resolve_meeting_hours_and_slots
from app.solver.validator import IndependentScheduleValidator

router = APIRouter(prefix="/schedules", tags=["Timetable Workspace & Publication"])


def _fetch_events_for_version(version_id: int, conn: DbDep, cipher: CipherDep) -> list[ScheduleEventRead]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, version_id, offering_id, faculty_id, room_id,
                   day_index, duration_slots, is_pinned, is_unassigned, encrypted_payload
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
        data = decrypt_row(cipher, "schedule_events", ev_id, row["encrypted_payload"])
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
                duration_slots=int(row.get("duration_slots") or 3),
                lecture_hours=float(data["lecture_hours"]) if data.get("lecture_hours") is not None else None,
                lab_hours=float(data["lab_hours"]) if data.get("lab_hours") is not None else None,
                session_index=int(data.get("session_index", 1)),
                weekly_count=int(data.get("weekly_count", 1)),
                is_pinned=bool(row["is_pinned"]),
                is_unassigned=bool(row["is_unassigned"]),
                color=data.get("color", "blue"),
            )
        )
    return events


@router.get("/versions", summary="List schedule versions for active term")
def list_schedule_versions(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    term_id: int | None = None,
) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        resolved_term_id = term_id or int(get_active_term_row(cur)["id"])
        cur.execute(
            """
            SELECT sv.id, sv.term_id, sv.solver_run_id, sv.state, sv.revision,
                   sv.is_hard_validated, sv.published_at, sv.encrypted_payload,
                   sv.created_at, sv.updated_at,
                   (SELECT COUNT(*) FROM schedule_events se WHERE se.version_id = sv.id) AS event_count
            FROM schedule_versions sv
            WHERE sv.term_id = %s
            ORDER BY sv.updated_at DESC, sv.id DESC;
            """,
            (resolved_term_id,),
        )
        rows = cur.fetchall()

    versions: list[dict[str, Any]] = []
    for row in rows:
        vid = int(row["id"])
        data = decrypt_row(cipher, "schedule_versions", vid, row["encrypted_payload"])
        versions.append(
            {
                "id": vid,
                "term_id": int(row["term_id"]),
                "solver_run_id": row.get("solver_run_id"),
                "state": str(row["state"]),
                "revision": int(row["revision"]),
                "label": str(data.get("label", f"{row['state']} v{row['revision']}")),
                "notes": data.get("notes"),
                "is_hard_validated": bool(row["is_hard_validated"]),
                "event_count": int(row["event_count"]),
                "published_at": row["published_at"].isoformat() if row.get("published_at") else None,
                "created_at": row["created_at"].isoformat(),
                "updated_at": row["updated_at"].isoformat(),
            }
        )
    return versions


@router.get("/active/detail", summary="Active timetable version metadata, events, and reference options")
def get_active_schedule_detail(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    version_id: int | None = None,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_row = get_active_term_row(cur)
        term_id = int(term_row["id"])
        term_data = decrypt_row(cipher, "terms", term_id, term_row["encrypted_payload"])

        if version_id is not None:
            cur.execute(
                """
                SELECT id, term_id, solver_run_id, state, revision, is_hard_validated,
                       published_at, encrypted_payload, created_at, updated_at
                FROM schedule_versions
                WHERE id = %s;
                """,
                (version_id,),
            )
            ver = cur.fetchone()
        else:
            ver = get_latest_version_row(cur, term_id)

        if ver is None:
            raise NotFoundError("No schedule versions exist for the active term.")

        vid = int(ver["id"])
        ver_data = decrypt_row(cipher, "schedule_versions", vid, ver["encrypted_payload"])

        # Compute weekday dates from term start_date
        start_str = term_data.get("start_date") or "2026-08-10"
        try:
            start_dt = date.fromisoformat(str(start_str))
        except ValueError:
            start_dt = date(2026, 8, 10)
        day_dates = {
            DAY_NAMES[i]: (start_dt + timedelta(days=i)).strftime("%d %b")
            for i in range(5)
        }

        cur.execute("SELECT id, encrypted_payload FROM rooms WHERE is_active = TRUE ORDER BY id ASC;")
        room_options = [
            {"id": int(r["id"]), "code": str(decrypt_row(cipher, "rooms", int(r["id"]), r["encrypted_payload"])["code"])}
            for r in cur.fetchall()
        ]
        cur.execute("SELECT id, encrypted_payload FROM faculty ORDER BY id ASC;")
        faculty_options = [
            {
                "id": int(r["id"]),
                "full_name": str(decrypt_row(cipher, "faculty", int(r["id"]), r["encrypted_payload"])["full_name"]),
            }
            for r in cur.fetchall()
        ]

    events = _fetch_events_for_version(vid, conn, cipher)
    sections = sorted({ev.section for ev in events if ev.section})
    return {
        "version": {
            "id": vid,
            "term_id": int(ver["term_id"]),
            "state": str(ver["state"]),
            "revision": int(ver["revision"]),
            "label": str(ver_data.get("label", f"{ver['state']} v{ver['revision']}")),
            "is_hard_validated": bool(ver["is_hard_validated"]),
            "updated_at": ver["updated_at"].isoformat(),
        },
        "day_dates": day_dates,
        "sections": sections,
        "rooms": room_options,
        "faculty": faculty_options,
        "events": [ev.model_dump() for ev in events],
    }


@router.get("/active", response_model=list[ScheduleEventRead], summary="View latest active-term timetable events")
def get_active_schedule(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[ScheduleEventRead]:
    with conn.cursor() as cur:
        term_row = get_active_term_row(cur)
        ver = get_latest_version_row(cur, int(term_row["id"]))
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


@router.post("/{version_id}/overrides", summary="Validate and apply manual override with optimistic lock (PRD §13)")
def apply_schedule_override(
    version_id: int,
    payload: ScheduleOverrideRequest,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, term_id, state, revision FROM schedule_versions WHERE id = %s;",
            (version_id,),
        )
        ver = cur.fetchone()
        if ver is None:
            raise NotFoundError(f"Schedule version {version_id} not found.")
        if int(ver["revision"]) != payload.expected_revision:
            raise ConflictError(
                f"Stale revision: expected {payload.expected_revision}, current is {ver['revision']}. Refresh and retry."
            )

        cur.execute(
            """
            SELECT id, offering_id, meeting_requirement_id, faculty_id, room_id,
                   day_index, start_slot, duration_slots, encrypted_payload
            FROM schedule_events
            WHERE id = %s AND version_id = %s;
            """,
            (payload.event_id, version_id),
        )
        ev_row = cur.fetchone()
        if ev_row is None:
            raise NotFoundError(f"Schedule event {payload.event_id} not found in version {version_id}.")
        ev_data = decrypt_row(cipher, "schedule_events", payload.event_id, ev_row["encrypted_payload"])

        new_room_id = payload.room_id if payload.room_id is not None else ev_row["room_id"]
        new_faculty_id = payload.faculty_id if payload.faculty_id is not None else ev_row["faculty_id"]

        term_id = int(ver["term_id"])
        bundle = load_term_instance(cur, cipher, term_id)
        target_mid = int(ev_row["meeting_requirement_id"] or ev_row["offering_id"] or ev_row["id"])
        m_dto = next((m for m in bundle.instance.meetings if m.meeting_id == target_mid), None)
        f_dto = next((f for f in bundle.instance.faculty if f.faculty_id == new_faculty_id), None)
        if m_dto is not None:
            new_lec_h, new_lab_h, dur = resolve_meeting_hours_and_slots(
                m_dto, f_dto, bundle.instance.slot_granularity_minutes
            )
        else:
            dur = int(ev_row["duration_slots"] or 3)
            new_lec_h = ev_data.get("lecture_hours")
            new_lab_h = ev_data.get("lab_hours")

        # Interval-aware hard conflict validation (H02 room, H03 faculty, H04 section)
        cur.execute(
            """
            SELECT id, faculty_id, room_id, start_slot, duration_slots, encrypted_payload
            FROM schedule_events
            WHERE version_id = %s AND id <> %s AND day_index = %s AND is_unassigned = FALSE;
            """,
            (version_id, payload.event_id, payload.day_index),
        )
        for peer in cur.fetchall():
            peer_start = int(peer["start_slot"]) if peer.get("start_slot") is not None else -100
            peer_dur = int(peer["duration_slots"] or 3)
            overlaps = payload.start_slot < (peer_start + peer_dur) and peer_start < (payload.start_slot + dur)
            if not overlaps:
                continue
            peer_data = decrypt_row(cipher, "schedule_events", int(peer["id"]), peer["encrypted_payload"])
            if new_room_id is not None and peer["room_id"] == new_room_id:
                raise ConflictError(f"Hard conflict (H02): room is already occupied by {peer_data.get('course_code')} at that slot.")
            if new_faculty_id is not None and peer["faculty_id"] == new_faculty_id:
                raise ConflictError(f"Hard conflict (H03): faculty member is already teaching {peer_data.get('course_code')} at that slot.")
            if peer_data.get("section") and peer_data.get("section") == ev_data.get("section"):
                raise ConflictError(f"Hard conflict (H04): section {ev_data.get('section')} already has {peer_data.get('course_code')} at that slot.")

        # Independent H01-H10 validation (H05 room suitability/capacity, H06 qualification/load, H07 window, H08 closures)
        validator = IndependentScheduleValidator()
        current_placements = load_version_placements(cur, version_id)
        candidate_placements = tuple(
            PlacementDTO(
                meeting_id=p.meeting_id,
                day_index=payload.day_index,
                start_slot=payload.start_slot,
                room_id=int(new_room_id) if new_room_id is not None else None,
                faculty_id=int(new_faculty_id) if new_faculty_id is not None else None,
                is_unassigned=False,
            )
            if p.meeting_id == target_mid
            else p
            for p in current_placements
        )
        baseline_report = validator.validate_schedule(bundle.instance, current_placements, allow_partial=True)
        candidate_report = validator.validate_schedule(bundle.instance, candidate_placements, allow_partial=True)
        baseline_sigs = {(v.rule_key, v.entity_type, str(v.entity_id), v.message) for v in baseline_report.violations}
        new_violations = [
            v
            for v in candidate_report.violations
            if (v.rule_key, v.entity_type, str(v.entity_id), v.message) not in baseline_sigs
        ]
        if new_violations:
            first_v = new_violations[0]
            raise ConflictError(f"Hard conflict ({first_v.rule_key}): {first_v.message}")

        # Resolve updated room code & faculty name
        if new_room_id is not None:
            cur.execute("SELECT encrypted_payload FROM rooms WHERE id = %s;", (new_room_id,))
            r_row = cur.fetchone()
            if r_row:
                ev_data["room_code"] = str(decrypt_row(cipher, "rooms", int(new_room_id), r_row["encrypted_payload"])["code"])
        if new_faculty_id is not None:
            cur.execute("SELECT encrypted_payload FROM faculty WHERE id = %s;", (new_faculty_id,))
            f_row = cur.fetchone()
            if f_row:
                ev_data["faculty_name"] = str(decrypt_row(cipher, "faculty", int(new_faculty_id), f_row["encrypted_payload"])["full_name"])

        start_time = time_from_slot(payload.start_slot)
        ev_data["start_time"] = start_time
        ev_data["end_time"] = end_time_from_start(start_time, dur)
        if new_lec_h is not None:
            ev_data["lecture_hours"] = new_lec_h
        if new_lab_h is not None:
            ev_data["lab_hours"] = new_lab_h
        ev_data["override_reason"] = payload.reason

        e_key, e_blob = encrypt_row(cipher, "schedule_events", payload.event_id, ev_data)
        cur.execute(
            """
            UPDATE schedule_events
            SET day_index = %s,
                start_slot = %s,
                duration_slots = %s,
                room_id = %s,
                faculty_id = %s,
                is_pinned = %s,
                encryption_key_id = %s,
                encrypted_payload = %s,
                updated_at = NOW()
            WHERE id = %s;
            """,
            (
                payload.day_index,
                payload.start_slot,
                dur,
                new_room_id,
                new_faculty_id,
                payload.pin_event,
                e_key,
                e_blob,
                payload.event_id,
            ),
        )
        cur.execute(
            """
            UPDATE schedule_versions
            SET revision = revision + 1, is_hard_validated = %s, updated_at = NOW()
            WHERE id = %s
            RETURNING revision;
            """,
            (candidate_report.is_valid, version_id),
        )
        new_revision = int(cur.fetchone()["revision"])

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=int(ver["term_id"]),
            action="MANUAL_OVERRIDE",
            resource_type="schedule_event",
            resource_id=payload.event_id,
            category="Workspace",
            description=f"Moved {ev_data.get('course_code')} ({ev_data.get('section')}) to {DAY_NAMES[payload.day_index]} {start_time} in {ev_data.get('room_code')}",
        )

    return {
        "message": "Manual override validated and saved.",
        "version_id": version_id,
        "new_revision": new_revision,
        "event_id": payload.event_id,
    }


def _transition_schedule(
    version_id: int,
    payload: WorkflowActionRequest,
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    *,
    target_state: str,
    review_action: str,
    audit_action: str,
    description_prefix: str,
    mark_official: bool = False,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, term_id, state, revision FROM schedule_versions WHERE id = %s;",
            (version_id,),
        )
        ver = cur.fetchone()
        if ver is None:
            raise NotFoundError(f"Schedule version {version_id} not found.")
        if int(ver["revision"]) != payload.expected_revision:
            raise ConflictError(
                f"Stale revision: expected {payload.expected_revision}, current is {ver['revision']}."
            )

        term_id = int(ver["term_id"])
        if mark_official:
            cur.execute(
                """
                UPDATE schedule_versions
                SET state = 'Published', revision = revision + 1, published_at = NOW(), updated_at = NOW()
                WHERE id = %s;
                """,
                (version_id,),
            )
            cur.execute(
                "UPDATE terms SET official_version_id = %s, updated_at = NOW() WHERE id = %s;",
                (version_id, term_id),
            )
        else:
            cur.execute(
                """
                UPDATE schedule_versions
                SET state = %s, revision = revision + 1, updated_at = NOW()
                WHERE id = %s;
                """,
                (target_state, version_id),
            )

        ra_id = next_id(cur, "reviews_approvals")
        ra_key, ra_blob = encrypt_row(
            cipher,
            "reviews_approvals",
            ra_id,
            {"reason": payload.reason or f"{review_action} via workspace"},
        )
        dept_id = principal.department_ids[0] if principal.department_ids else None
        cur.execute(
            """
            INSERT INTO reviews_approvals (
                id, schedule_version_id, department_id, action, actor_user_id,
                encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s);
            """,
            (ra_id, version_id, dept_id, review_action, principal.user_id, ra_key, ra_blob),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action=audit_action,
            resource_type="schedule_version",
            resource_id=version_id,
            category="Review",
            description=f"{description_prefix} (Version #{version_id})",
        )
    return MessageResponse(message=f"Schedule version #{version_id} moved to {target_state}.", scaffold=False)


@router.post("/{version_id}/submit-review", response_model=MessageResponse, summary="Advance draft schedule to review (PRD §13)")
def submit_schedule_review(
    version_id: int,
    payload: WorkflowActionRequest,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    return _transition_schedule(
        version_id,
        payload,
        principal,
        conn,
        cipher,
        target_state="InReview",
        review_action="SubmitReview",
        audit_action="SUBMIT_REVIEW",
        description_prefix="Submitted schedule version for department review",
    )


@router.post("/{version_id}/approve", response_model=MessageResponse, summary="Approve validated schedule (PRD §13)")
def approve_schedule(
    version_id: int,
    payload: WorkflowActionRequest,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    return _transition_schedule(
        version_id,
        payload,
        principal,
        conn,
        cipher,
        target_state="Approved",
        review_action="Approve",
        audit_action="APPROVE_SCHEDULE",
        description_prefix="Approved validated schedule version",
    )


@router.post("/{version_id}/publish", response_model=MessageResponse, summary="Atomically publish official term schedule (PRD §13)")
def publish_schedule(
    version_id: int,
    payload: WorkflowActionRequest,
    principal: AdminOnlyDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    return _transition_schedule(
        version_id,
        payload,
        principal,
        conn,
        cipher,
        target_state="Published",
        review_action="Publish",
        audit_action="PUBLISH_SCHEDULE",
        description_prefix="Published official term schedule",
        mark_official=True,
    )
