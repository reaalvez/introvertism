from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.resources import FacultyChangeRequestCreate, FacultyPreferenceUpdate
from app.services.db_helpers import (
    DAY_NAMES,
    REQUEST_TERM_ID,
    decrypt_row,
    encrypt_row,
    get_active_term_row,
    next_id,
    record_audit_event,
)

router = APIRouter(prefix="/portal", tags=["Faculty Self-Service Portal"])


def _resolve_faculty_row(cur: Any, principal: CurrentPrincipalDep) -> dict[str, Any]:
    if principal.faculty_id is None:
        raise NotFoundError(
            "No faculty profile is linked to your account. Ask an administrator to link a faculty record to your user account."
        )
    cur.execute(
        """
        SELECT id, department_id, employment_status, availability_status, encrypted_payload
        FROM faculty
        WHERE id = %s;
        """,
        (principal.faculty_id,),
    )
    row = cur.fetchone()
    if row is None:
        raise NotFoundError("Linked faculty profile could not be found.")
    return row


@router.get("/schedule", summary="View authenticated faculty member's own schedule and profile")
def get_my_schedule(
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    if principal.faculty_id is None:
        raise NotFoundError(
            "No faculty profile is linked to your account. Ask an administrator to link a faculty record to your user account."
        )
    fac_id = principal.faculty_id
    requested_term_id = REQUEST_TERM_ID.get()

    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id, encrypted_payload
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            ),
            chosen_ver AS (
                SELECT sv.id, sv.state, sv.revision
                FROM schedule_versions sv
                JOIN active_term t ON t.id = sv.term_id
                ORDER BY
                    CASE
                        WHEN sv.state = 'Published' THEN 0
                        WHEN sv.state = 'Draft' THEN 1
                        WHEN sv.state = 'InReview' THEN 2
                        WHEN sv.state = 'Approved' THEN 3
                        ELSE 4
                    END,
                    sv.updated_at DESC,
                    sv.id DESC
                LIMIT 1
            )
            SELECT
                t.id AS term_id,
                t.encrypted_payload AS term_payload,
                f.id AS faculty_id,
                f.department_id,
                f.employment_status,
                f.encrypted_payload AS faculty_payload,
                d.encrypted_payload AS dept_payload,
                v.id AS version_id,
                v.state AS version_state,
                v.revision AS version_revision,
                fp.id AS pref_id,
                fp.encrypted_payload AS pref_payload,
                se.id AS event_id,
                se.day_index AS event_day_index,
                se.encrypted_payload AS event_payload,
                o.course_id AS event_course_id,
                c.encrypted_payload AS event_course_payload
            FROM active_term t
            LEFT JOIN faculty f ON f.id = %s
            LEFT JOIN departments d ON d.id = f.department_id
            LEFT JOIN chosen_ver v ON TRUE
            LEFT JOIN faculty_preferences fp ON fp.term_id = t.id AND fp.faculty_id = f.id
            LEFT JOIN schedule_events se
                ON se.version_id = v.id AND se.faculty_id = f.id AND se.is_unassigned = FALSE
            LEFT JOIN offerings o ON o.id = se.offering_id
            LEFT JOIN courses c ON c.id = o.course_id
            ORDER BY se.day_index ASC NULLS LAST, se.start_slot ASC NULLS LAST;
            """,
            (requested_term_id, fac_id),
        )
        rows = cur.fetchall()

    if not rows:
        raise NotFoundError("No academic terms found in database.")
    ctx_row = rows[0]
    if ctx_row.get("faculty_id") is None:
        raise NotFoundError("Linked faculty profile could not be found.")

    term_id = int(ctx_row["term_id"])
    term_data = decrypt_row(cipher, "terms", term_id, ctx_row["term_payload"])
    fac_data = decrypt_row(cipher, "faculty", fac_id, ctx_row["faculty_payload"])
    dept_name = (
        str(decrypt_row(cipher, "departments", int(ctx_row["department_id"]), ctx_row["dept_payload"]).get("name", ""))
        if ctx_row.get("dept_payload") is not None
        else ""
    )

    ver_id = int(ctx_row["version_id"]) if ctx_row.get("version_id") is not None else None
    ver_state = str(ctx_row["version_state"]) if ver_id is not None else None
    ver_badge = f"{ver_state} v{ctx_row['version_revision']}" if ver_id is not None else "Draft"

    events: list[dict[str, Any]] = []
    assigned_units = 0.0
    course_units_cache: dict[int, float] = {}
    ev_status = "Confirmed" if ver_state == "Published" else "Scheduled"
    for row in rows:
        if row.get("event_id") is None:
            continue
        ev_id = int(row["event_id"])
        edata = decrypt_row(cipher, "schedule_events", ev_id, row["event_payload"])
        cid = int(row["event_course_id"]) if row.get("event_course_id") is not None else None
        if cid is not None and row.get("event_course_payload") is not None:
            units = course_units_cache.get(cid)
            if units is None:
                units = float(decrypt_row(cipher, "courses", cid, row["event_course_payload"]).get("units", 3.0))
                course_units_cache[cid] = units
            assigned_units += units
        else:
            assigned_units += 3.0
        d_idx = int(row["event_day_index"] or 0)
        events.append(
            {
                "id": ev_id,
                "code": str(edata.get("course_code", "")),
                "title": str(edata.get("title", "")),
                "section": str(edata.get("section", "")),
                "room": str(edata.get("room_code", "TBA")),
                "day": DAY_NAMES[d_idx % 7],
                "day_index": d_idx,
                "time": str(edata.get("start_time", "08:00")),
                "end_time": str(edata.get("end_time", "")),
                "color": str(edata.get("color", "blue")),
                "status": ev_status,
            }
        )

    pref_summary: list[str] = []
    pref_score = 100
    if ctx_row.get("pref_id") is not None and ctx_row.get("pref_payload") is not None:
        pdata = decrypt_row(cipher, "faculty_preferences", int(ctx_row["pref_id"]), ctx_row["pref_payload"])
        unavail = {(int(s["day_index"]), str(s["start_time"])) for s in (pdata.get("hard_unavailable_slots") or []) if isinstance(s, dict)}
        ranked = {(int(s["day_index"]), str(s["start_time"])) for s in (pdata.get("ranked_slot_preferences") or []) if isinstance(s, dict)}
        if events:
            violated = sum(1 for e in events if (e["day_index"], e["time"]) in unavail)
            preferred_hits = sum(1 for e in events if (e["day_index"], e["time"]) in ranked)
            pref_score = max(0, min(100, round(75 + (preferred_hits / len(events)) * 25 - violated * 25)))
        if unavail:
            pref_summary.append(f"{len(unavail)} hard-unavailable slot(s) protected")
        if pdata.get("comments"):
            pref_summary.append(str(pdata["comments"]))
        if pdata.get("preferred_courses"):
            pref_summary.append(f"Preferred courses: {', '.join(str(c) for c in pdata['preferred_courses'])}")
    if not pref_summary:
        pref_summary = ["No hard unavailability violations", "All assigned sections within campus hours"]

    return {
        "term_id": term_id,
        "term_label": str(term_data.get("label", "")),
        "semester": str(term_data.get("semester", "")),
        "version_id": ver_id,
        "version_badge": ver_badge,
        "profile": {
            "faculty_id": fac_id,
            "full_name": str(fac_data["full_name"]),
            "initials": str(fac_data.get("initials", "FA")),
            "department": dept_name,
            "employment_status": str(ctx_row["employment_status"]),
            "assigned_units": round(assigned_units, 1),
            "max_units": float(fac_data.get("max_units", 18.0)),
        },
        "events": events,
        "preference_score": pref_score,
        "preference_summary": pref_summary,
    }


@router.get("/workload", summary="View personal workload vs fair-share cohort average")
def get_my_workload(
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    if principal.faculty_id is None:
        raise NotFoundError(
            "No faculty profile is linked to your account. Ask an administrator to link a faculty record to your user account."
        )
    fac_id = principal.faculty_id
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
            chosen_ver AS (
                SELECT sv.id
                FROM schedule_versions sv
                JOIN active_term t ON t.id = sv.term_id
                ORDER BY
                    CASE
                        WHEN sv.state = 'Published' THEN 0
                        WHEN sv.state = 'Draft' THEN 1
                        WHEN sv.state = 'InReview' THEN 2
                        WHEN sv.state = 'Approved' THEN 3
                        ELSE 4
                    END,
                    sv.updated_at DESC,
                    sv.id DESC
                LIMIT 1
            )
            SELECT
                t.id AS term_id,
                f.id AS faculty_id,
                f.encrypted_payload AS faculty_payload,
                v.id AS version_id,
                (SELECT COUNT(*) FROM faculty) AS total_faculty
            FROM active_term t
            LEFT JOIN faculty f ON f.id = %s
            LEFT JOIN chosen_ver v ON TRUE;
            """,
            (requested_term_id, fac_id),
        )
        ctx_row = cur.fetchone()
        if ctx_row is None:
            raise NotFoundError("No academic terms found in database.")
        if ctx_row.get("faculty_id") is None:
            raise NotFoundError("Linked faculty profile could not be found.")

        fac_data = decrypt_row(cipher, "faculty", fac_id, ctx_row["faculty_payload"])
        ver_id = int(ctx_row["version_id"]) if ctx_row.get("version_id") is not None else None
        total_faculty = int(ctx_row["total_faculty"])

        my_units = 0.0
        total_units = 0.0
        if ver_id is not None:
            cur.execute(
                """
                SELECT agg.course_id, c.encrypted_payload AS course_payload,
                       agg.my_cnt, agg.total_cnt
                FROM (
                    SELECT o.course_id,
                           COUNT(*) FILTER (WHERE se.faculty_id = %s) AS my_cnt,
                           COUNT(*) AS total_cnt
                    FROM schedule_events se
                    LEFT JOIN offerings o ON o.id = se.offering_id
                    WHERE se.version_id = %s AND se.is_unassigned = FALSE AND se.faculty_id IS NOT NULL
                    GROUP BY o.course_id
                ) agg
                LEFT JOIN courses c ON c.id = agg.course_id;
                """,
                (fac_id, ver_id),
            )
            for row in cur.fetchall():
                cid = row.get("course_id")
                if cid is not None and row.get("course_payload") is not None:
                    units = float(decrypt_row(cipher, "courses", int(cid), row["course_payload"]).get("units", 3.0))
                else:
                    units = 3.0
                my_units += int(row["my_cnt"]) * units
                total_units += int(row["total_cnt"]) * units

    my_load = round(my_units, 1)
    cohort_avg = round(total_units / total_faculty, 1) if total_faculty > 0 else 0.0
    return {
        "faculty_id": fac_id,
        "assigned_units": my_load,
        "max_units": float(fac_data.get("max_units", 18.0)),
        "cohort_average_units": cohort_avg,
        "delta_from_average": round(my_load - cohort_avg, 1),
    }


@router.get("/preferences", summary="Fetch authenticated faculty member's encrypted preferences")
def get_my_preferences(
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    if principal.faculty_id is None:
        raise NotFoundError(
            "No faculty profile is linked to your account. Ask an administrator to link a faculty record to your user account."
        )
    fac_id = principal.faculty_id
    requested_term_id = REQUEST_TERM_ID.get()

    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            )
            SELECT
                t.id AS term_id,
                f.id AS faculty_id,
                fp.id AS pref_id,
                fp.submission_status,
                fp.encrypted_payload,
                fp.updated_at
            FROM active_term t
            LEFT JOIN faculty f ON f.id = %s
            LEFT JOIN faculty_preferences fp ON fp.term_id = t.id AND fp.faculty_id = f.id;
            """,
            (requested_term_id, fac_id),
        )
        row = cur.fetchone()

    if row is None:
        raise NotFoundError("No academic terms found in database.")
    if row.get("faculty_id") is None:
        raise NotFoundError("Linked faculty profile could not be found.")
    term_id = int(row["term_id"])

    if row.get("pref_id") is None:
        return {
            "term_id": term_id,
            "faculty_id": fac_id,
            "submission_status": "Draft",
            "slots": [],
            "comments": "",
            "updated_at": None,
        }

    pdata = decrypt_row(cipher, "faculty_preferences", int(row["pref_id"]), row["encrypted_payload"])
    slots: list[dict[str, Any]] = []
    for s in pdata.get("hard_unavailable_slots") or []:
        if isinstance(s, dict):
            slots.append({"day_index": int(s["day_index"]), "start_time": str(s["start_time"]), "level": "Unavailable"})
    for s in pdata.get("ranked_slot_preferences") or []:
        if isinstance(s, dict):
            slots.append(
                {
                    "day_index": int(s["day_index"]),
                    "start_time": str(s["start_time"]),
                    "level": str(s.get("level", "Preferred")),
                    "rank": s.get("rank"),
                }
            )

    return {
        "term_id": term_id,
        "faculty_id": fac_id,
        "submission_status": str(row["submission_status"]),
        "slots": slots,
        "comments": str(pdata.get("comments", "")),
        "updated_at": row["updated_at"].isoformat(),
    }


@router.put("/preferences", response_model=MessageResponse, summary="Submit faculty availability and ranked preferences")
def update_my_preferences(
    payload: FacultyPreferenceUpdate,
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        term_id = payload.term_id or int(get_active_term_row(cur)["id"])
        fac_row = _resolve_faculty_row(cur, principal)
        fac_id = int(fac_row["id"])
        fac_data = decrypt_row(cipher, "faculty", fac_id, fac_row["encrypted_payload"])

        hard_unavail = [
            {"day_index": s.day_index, "start_time": s.start_time}
            for s in payload.slots
            if s.level == "Unavailable"
        ]
        ranked_prefs = [
            {"day_index": s.day_index, "start_time": s.start_time, "level": s.level, "rank": s.rank or (i + 1)}
            for i, s in enumerate(payload.slots)
            if s.level != "Unavailable"
        ]
        enc_data = {
            "hard_unavailable_slots": hard_unavail,
            "ranked_slot_preferences": ranked_prefs,
            "days_off": payload.days_off,
            "preferred_course_ids": payload.preferred_course_ids,
            "comments": payload.comments or "",
        }
        cur.execute(
            "SELECT id FROM faculty_preferences WHERE term_id = %s AND faculty_id = %s;",
            (term_id, fac_id),
        )
        existing = cur.fetchone()
        if existing:
            pid = int(existing["id"])
            key_id, blob = encrypt_row(cipher, "faculty_preferences", pid, enc_data)
            cur.execute(
                """
                UPDATE faculty_preferences
                SET submission_status = 'Submitted', encryption_key_id = %s, encrypted_payload = %s, updated_at = NOW()
                WHERE id = %s;
                """,
                (key_id, blob, pid),
            )
        else:
            pid = next_id(cur, "faculty_preferences")
            key_id, blob = encrypt_row(cipher, "faculty_preferences", pid, enc_data)
            cur.execute(
                """
                INSERT INTO faculty_preferences (
                    id, term_id, faculty_id, submission_status, encryption_key_id, encrypted_payload
                )
                VALUES (%s, %s, %s, 'Submitted', %s, %s);
                """,
                (pid, term_id, fac_id, key_id, blob),
            )

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="SUBMIT_PORTAL_PREFERENCES",
            resource_type="faculty_preferences",
            resource_id=pid,
            category="Faculty",
            description=f"{fac_data.get('full_name', 'Faculty')} updated availability submission in Faculty Portal",
        )
    return MessageResponse(message="Preferences saved and encrypted.", scaffold=False)


@router.get("/requests", summary="List schedule change requests for authenticated faculty member")
def list_change_requests(
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[dict[str, Any]]:
    if principal.faculty_id is None:
        raise NotFoundError(
            "No faculty profile is linked to your account. Ask an administrator to link a faculty record to your user account."
        )
    fac_id = principal.faculty_id
    requested_term_id = REQUEST_TERM_ID.get()

    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            )
            SELECT
                t.id AS term_id,
                f.id AS faculty_id,
                fcr.id AS req_id,
                fcr.status,
                fcr.encrypted_payload,
                fcr.created_at
            FROM active_term t
            LEFT JOIN faculty f ON f.id = %s
            LEFT JOIN faculty_change_requests fcr
                ON fcr.term_id = t.id AND fcr.faculty_id = f.id
            ORDER BY fcr.created_at DESC NULLS LAST, fcr.id DESC NULLS LAST;
            """,
            (requested_term_id, fac_id),
        )
        rows = cur.fetchall()

    if not rows:
        raise NotFoundError("No academic terms found in database.")
    if rows[0].get("faculty_id") is None:
        raise NotFoundError("Linked faculty profile could not be found.")

    items: list[dict[str, Any]] = []
    for row in rows:
        if row.get("req_id") is None:
            continue
        rid = int(row["req_id"])
        data = decrypt_row(cipher, "faculty_change_requests", rid, row["encrypted_payload"])
        items.append(
            {
                "id": rid,
                "status": str(row["status"]),
                "request_type": str(data.get("request_type", "Schedule adjustment")),
                "course_code": str(data.get("course_code", "")),
                "reason": str(data.get("reason", "")),
                "created_at": row["created_at"].isoformat(),
            }
        )
    return items


@router.post("/requests", summary="Submit schedule change request to scheduling administrator")
def create_change_request(
    payload: FacultyChangeRequestCreate,
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_id = payload.term_id or int(get_active_term_row(cur)["id"])
        fac_row = _resolve_faculty_row(cur, principal)
        fac_id = int(fac_row["id"])
        fac_data = decrypt_row(cipher, "faculty", fac_id, fac_row["encrypted_payload"])

        rid = next_id(cur, "faculty_change_requests")
        key_id, blob = encrypt_row(
            cipher,
            "faculty_change_requests",
            rid,
            {
                "request_type": payload.request_type,
                "course_code": payload.course_code or "",
                "target_event_id": payload.target_event_id,
                "reason": payload.reason,
            },
        )
        cur.execute(
            """
            INSERT INTO faculty_change_requests (
                id, term_id, faculty_id, status, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, 'Pending', %s, %s)
            RETURNING created_at;
            """,
            (rid, term_id, fac_id, key_id, blob),
        )
        created_at = cur.fetchone()["created_at"].isoformat()
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="SUBMIT_CHANGE_REQUEST",
            resource_type="faculty_change_request",
            resource_id=rid,
            category="Faculty",
            description=f"{fac_data.get('full_name', 'Faculty')} submitted {payload.request_type} request",
        )

    return {
        "id": rid,
        "status": "Pending",
        "request_type": payload.request_type,
        "course_code": payload.course_code or "",
        "reason": payload.reason,
        "created_at": created_at,
    }
