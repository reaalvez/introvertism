from statistics import mean
from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.resources import FacultyChangeRequestCreate, FacultyPreferenceUpdate
from app.services.db_helpers import (
    DAY_NAMES,
    decrypt_row,
    encrypt_row,
    get_active_term_row,
    get_latest_version_row,
    next_id,
    record_audit_event,
)

router = APIRouter(prefix="/portal", tags=["Faculty Self-Service Portal"])


def _resolve_faculty_row(cur: Any, principal: CurrentPrincipalDep) -> dict[str, Any]:
    if principal.faculty_id is not None:
        cur.execute(
            """
            SELECT id, department_id, employment_status, availability_status, encrypted_payload
            FROM faculty
            WHERE id = %s;
            """,
            (principal.faculty_id,),
        )
        row = cur.fetchone()
        if row:
            return row
    # Admin / Coordinator preview falls back to first seeded faculty member
    cur.execute(
        """
        SELECT id, department_id, employment_status, availability_status, encrypted_payload
        FROM faculty
        ORDER BY id ASC
        LIMIT 1;
        """
    )
    row = cur.fetchone()
    if row is None:
        raise NotFoundError("No faculty profile found.")
    return row


@router.get("/schedule", summary="View authenticated faculty member's own schedule and profile")
def get_my_schedule(
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_row = get_active_term_row(cur)
        term_id = int(term_row["id"])
        term_data = decrypt_row(cipher, "terms", term_id, term_row["encrypted_payload"])

        fac_row = _resolve_faculty_row(cur, principal)
        fac_id = int(fac_row["id"])
        fac_data = decrypt_row(cipher, "faculty", fac_id, fac_row["encrypted_payload"])

        cur.execute("SELECT encrypted_payload FROM departments WHERE id = %s;", (fac_row["department_id"],))
        dept_row = cur.fetchone()
        dept_name = (
            str(decrypt_row(cipher, "departments", int(fac_row["department_id"]), dept_row["encrypted_payload"]).get("name", ""))
            if dept_row
            else ""
        )

        ver = get_latest_version_row(cur, term_id, state="Published") or get_latest_version_row(cur, term_id)
        ver_id = int(ver["id"]) if ver else None
        ver_badge = f"{ver['state']} v{ver['revision']}" if ver else "Draft"

        cur.execute("SELECT id, encrypted_payload FROM courses;")
        courses = {
            int(r["id"]): decrypt_row(cipher, "courses", int(r["id"]), r["encrypted_payload"])
            for r in cur.fetchall()
        }

        events: list[dict[str, Any]] = []
        assigned_units = 0.0
        if ver_id is not None:
            cur.execute(
                """
                SELECT se.id, se.day_index, se.is_pinned, se.encrypted_payload, o.course_id
                FROM schedule_events se
                LEFT JOIN offerings o ON o.id = se.offering_id
                WHERE se.version_id = %s AND se.faculty_id = %s AND se.is_unassigned = FALSE
                ORDER BY se.day_index ASC, se.start_slot ASC;
                """,
                (ver_id, fac_id),
            )
            for row in cur.fetchall():
                ev_id = int(row["id"])
                edata = decrypt_row(cipher, "schedule_events", ev_id, row["encrypted_payload"])
                cid = int(row["course_id"]) if row.get("course_id") is not None else None
                assigned_units += float(courses.get(cid, {}).get("units", 3.0)) if cid else 3.0
                d_idx = int(row["day_index"] or 0)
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
                        "status": "Confirmed" if ver and ver["state"] == "Published" else "Scheduled",
                    }
                )

        # Fetch saved preferences to compute satisfaction score & summary
        cur.execute(
            "SELECT id, submission_status, encrypted_payload FROM faculty_preferences WHERE term_id = %s AND faculty_id = %s;",
            (term_id, fac_id),
        )
        pref_row = cur.fetchone()
        pref_summary: list[str] = []
        pref_score = 100
        if pref_row:
            pdata = decrypt_row(cipher, "faculty_preferences", int(pref_row["id"]), pref_row["encrypted_payload"])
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
            "employment_status": str(fac_row["employment_status"]),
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
    with conn.cursor() as cur:
        term_id = int(get_active_term_row(cur)["id"])
        fac_row = _resolve_faculty_row(cur, principal)
        fac_id = int(fac_row["id"])
        fac_data = decrypt_row(cipher, "faculty", fac_id, fac_row["encrypted_payload"])
        ver = get_latest_version_row(cur, term_id, state="Published") or get_latest_version_row(cur, term_id)
        ver_id = int(ver["id"]) if ver else None

        cur.execute("SELECT id, encrypted_payload FROM courses;")
        courses = {
            int(r["id"]): decrypt_row(cipher, "courses", int(r["id"]), r["encrypted_payload"])
            for r in cur.fetchall()
        }
        cur.execute("SELECT id FROM faculty;")
        all_fids = [int(r["id"]) for r in cur.fetchall()]
        loads = {fid: 0.0 for fid in all_fids}
        if ver_id is not None:
            cur.execute(
                """
                SELECT se.faculty_id, o.course_id
                FROM schedule_events se
                LEFT JOIN offerings o ON o.id = se.offering_id
                WHERE se.version_id = %s AND se.is_unassigned = FALSE AND se.faculty_id IS NOT NULL;
                """,
                (ver_id,),
            )
            for ev in cur.fetchall():
                fid = int(ev["faculty_id"])
                cid = int(ev["course_id"]) if ev.get("course_id") is not None else None
                loads[fid] = loads.get(fid, 0.0) + (float(courses.get(cid, {}).get("units", 3.0)) if cid else 3.0)

    my_load = round(loads.get(fac_id, 0.0), 1)
    cohort_avg = round(mean(loads.values()), 1) if loads else 0.0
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
    with conn.cursor() as cur:
        term_id = int(get_active_term_row(cur)["id"])
        fac_row = _resolve_faculty_row(cur, principal)
        fac_id = int(fac_row["id"])
        cur.execute(
            """
            SELECT id, submission_status, expires_at, encrypted_payload, updated_at
            FROM faculty_preferences
            WHERE term_id = %s AND faculty_id = %s;
            """,
            (term_id, fac_id),
        )
        pref_row = cur.fetchone()

    if pref_row is None:
        return {
            "term_id": term_id,
            "faculty_id": fac_id,
            "submission_status": "Draft",
            "slots": [],
            "comments": "",
            "updated_at": None,
        }

    pdata = decrypt_row(cipher, "faculty_preferences", int(pref_row["id"]), pref_row["encrypted_payload"])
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
        "submission_status": str(pref_row["submission_status"]),
        "slots": slots,
        "comments": str(pdata.get("comments", "")),
        "updated_at": pref_row["updated_at"].isoformat(),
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
    with conn.cursor() as cur:
        term_id = int(get_active_term_row(cur)["id"])
        fac_row = _resolve_faculty_row(cur, principal)
        fac_id = int(fac_row["id"])
        cur.execute(
            """
            SELECT id, status, encrypted_payload, created_at
            FROM faculty_change_requests
            WHERE term_id = %s AND faculty_id = %s
            ORDER BY created_at DESC, id DESC;
            """,
            (term_id, fac_id),
        )
        rows = cur.fetchall()

    items: list[dict[str, Any]] = []
    for row in rows:
        rid = int(row["id"])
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
