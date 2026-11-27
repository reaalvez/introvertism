from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.resources import (
    FacultyCourseHoursUpdate,
    FacultyCreate,
    FacultyPreferenceUpdate,
    FacultyRead,
)
from app.services.db_helpers import (
    DAY_NAMES,
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    get_latest_version_row,
    next_id,
    record_audit_event,
)

router = APIRouter(prefix="/faculty", tags=["Faculty & Qualifications"])


@router.get("", response_model=list[FacultyRead], summary="List faculty members with decrypted loads and preferences")
def list_faculty(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[FacultyRead]:
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        version_row = get_latest_version_row(cur, term_id)
        version_id = int(version_row["id"]) if version_row else None

        cur.execute("SELECT id, encrypted_payload FROM departments;")
        depts = {
            int(r["id"]): decrypt_row(cipher, "departments", int(r["id"]), r["encrypted_payload"])
            for r in cur.fetchall()
        }
        cur.execute("SELECT id, encrypted_payload FROM courses;")
        courses = {
            int(r["id"]): decrypt_row(cipher, "courses", int(r["id"]), r["encrypted_payload"])
            for r in cur.fetchall()
        }

        # Assigned units per faculty from active schedule version (deduplicated per offering so split sessions don't double-count)
        assigned_units_map: dict[int, float] = {}
        if version_id is not None:
            cur.execute(
                """
                SELECT DISTINCT se.faculty_id, se.offering_id, o.course_id
                FROM schedule_events se
                LEFT JOIN offerings o ON o.id = se.offering_id
                WHERE se.version_id = %s AND se.is_unassigned = FALSE AND se.faculty_id IS NOT NULL;
                """,
                (version_id,),
            )
            for ev in cur.fetchall():
                fid = int(ev["faculty_id"])
                cid = int(ev["course_id"]) if ev.get("course_id") is not None else None
                units = float(courses.get(cid, {}).get("units", 3.0)) if cid else 3.0
                assigned_units_map[fid] = assigned_units_map.get(fid, 0.0) + units

        # Qualifications per faculty
        cur.execute("SELECT faculty_id, course_id FROM faculty_qualifications ORDER BY course_id ASC;")
        quals_map: dict[int, list[int]] = {}
        for q in cur.fetchall():
            quals_map.setdefault(int(q["faculty_id"]), []).append(int(q["course_id"]))

        # Preferences per faculty for active term
        cur.execute(
            "SELECT id, faculty_id, encrypted_payload FROM faculty_preferences WHERE term_id = %s;",
            (term_id,),
        )
        prefs_map: dict[int, dict[str, object]] = {}
        for p in cur.fetchall():
            prefs_map[int(p["faculty_id"])] = decrypt_row(
                cipher, "faculty_preferences", int(p["id"]), p["encrypted_payload"]
            )

        cur.execute(
            """
            SELECT id, department_id, employment_status, availability_status, encrypted_payload
            FROM faculty
            ORDER BY id ASC;
            """
        )
        rows = cur.fetchall()

    results: list[FacultyRead] = []
    for row in rows:
        fid = int(row["id"])
        data = decrypt_row(cipher, "faculty", fid, row["encrypted_payload"])
        dept = depts.get(int(row["department_id"]), {})
        qual_ids = quals_map.get(fid, [])
        qual_codes = [str(courses[cid]["code"]) for cid in qual_ids if cid in courses]

        pref = prefs_map.get(fid, {})
        ranked = pref.get("ranked_slot_preferences") or []
        unavail = pref.get("hard_unavailable_slots") or []
        available_keys = [
            f"{DAY_NAMES[int(s['day_index']) % 7]}-{s['start_time']}"
            for s in ranked
            if isinstance(s, dict) and s.get("level", "Preferred") in ("Preferred", "Available")
        ]
        unavailable_keys = [
            f"{DAY_NAMES[int(s['day_index']) % 7]}-{s['start_time']}"
            for s in unavail
            if isinstance(s, dict)
        ]
        avail_pct = max(50, min(100, round(((35 - len(unavailable_keys)) / 35.0) * 100)))

        raw_overrides = data.get("course_hour_overrides") or {}
        clean_overrides: dict[int, dict[str, float]] = {}
        if isinstance(raw_overrides, dict):
            for k_cid, pair in raw_overrides.items():
                try:
                    cid_int = int(k_cid)
                    if isinstance(pair, dict):
                        clean_overrides[cid_int] = {
                            "lecture_hours": float(pair.get("lecture_hours", 0.0)),
                            "lab_hours": float(pair.get("lab_hours", 0.0)),
                        }
                except (TypeError, ValueError):
                    continue

        results.append(
            FacultyRead(
                id=fid,
                department_id=int(row["department_id"]),
                department_name=str(dept.get("name") or dept.get("code", "")),
                full_name=str(data["full_name"]),
                initials=str(data.get("initials", "FA")),
                employment_status=row["employment_status"],
                availability_status=row["availability_status"],
                max_units=float(data.get("max_units", 18.0)),
                deloading_units=float(data.get("deloading_units", 0.0)),
                specialization=data.get("specialization"),
                max_consecutive_hours=int(data.get("max_consecutive_hours", 6)),
                assigned_units=round(assigned_units_map.get(fid, 0.0), 1),
                availability_percent=avail_pct,
                qualified_course_ids=qual_ids,
                qualified_course_codes=qual_codes,
                course_hour_overrides=clean_overrides,
                available_slot_keys=available_keys,
                unavailable_slot_keys=unavailable_keys,
            )
        )
    return results


@router.post("", response_model=FacultyRead, summary="Create faculty member (encrypted at rest)")
def create_faculty(
    payload: FacultyCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> FacultyRead:
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        fid = next_id(cur, "faculty")
        emp_code = f"EMP-{fid:03d}"
        emp_idx = cipher.blind_index(emp_code, purpose="faculty.employee_code")
        key_id, blob = encrypt_row(
            cipher,
            "faculty",
            fid,
            {
                "employee_code": emp_code,
                "full_name": payload.full_name,
                "initials": payload.initials.upper(),
                "max_units": payload.max_units,
                "deloading_units": payload.deloading_units,
                "specialization": payload.specialization,
                "max_consecutive_hours": payload.max_consecutive_hours,
            },
        )
        cur.execute(
            """
            INSERT INTO faculty (
                id, department_id, employee_code_blind_idx,
                employment_status, availability_status, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, 'Available', %s, %s);
            """,
            (fid, payload.department_id, emp_idx, payload.employment_status, key_id, blob),
        )
        cur.execute("SELECT encrypted_payload FROM departments WHERE id = %s;", (payload.department_id,))
        d_row = cur.fetchone()
        dept_name = (
            str(decrypt_row(cipher, "departments", payload.department_id, d_row["encrypted_payload"]).get("name", ""))
            if d_row
            else ""
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="CREATE_FACULTY",
            resource_type="faculty",
            resource_id=fid,
            category="Faculty",
            description=f"Added faculty member {payload.full_name} ({emp_code})",
        )
    return FacultyRead(
        id=fid,
        **payload.model_dump(),
        department_name=dept_name,
        availability_status="Available",
        assigned_units=0.0,
        availability_percent=100,
        qualified_course_ids=[],
        qualified_course_codes=[],
        available_slot_keys=[],
        unavailable_slot_keys=[],
    )


@router.put("/{faculty_id}/qualifications", response_model=MessageResponse, summary="Update course-faculty qualification matrix")
def update_qualifications(
    faculty_id: int,
    course_ids: list[int],
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute("SELECT id, encrypted_payload FROM faculty WHERE id = %s;", (faculty_id,))
        fac = cur.fetchone()
        if fac is None:
            raise NotFoundError(f"Faculty member {faculty_id} not found.")
        fac_data = decrypt_row(cipher, "faculty", faculty_id, fac["encrypted_payload"])

        cur.execute("DELETE FROM faculty_qualifications WHERE faculty_id = %s;", (faculty_id,))
        for cid in sorted(set(course_ids)):
            cur.execute(
                """
                INSERT INTO faculty_qualifications (faculty_id, course_id, proficiency_level)
                VALUES (%s, %s, 5)
                ON CONFLICT (faculty_id, course_id) DO NOTHING;
                """,
                (faculty_id, cid),
            )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=get_active_term_id(cur),
            action="UPDATE_QUALIFICATIONS",
            resource_type="faculty",
            resource_id=faculty_id,
            category="Faculty",
            description=f"Updated qualified courses for {fac_data.get('full_name', faculty_id)} ({len(set(course_ids))} courses)",
        )
    return MessageResponse(message="Faculty qualifications updated.", scaffold=False)


@router.put(
    "/{faculty_id}/course-hours",
    response_model=MessageResponse,
    summary="Update professor-specific LEC/LAB hours per subject and max consecutive hours",
)
def update_faculty_course_hours(
    faculty_id: int,
    payload: FacultyCourseHoursUpdate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute("SELECT id, encrypted_payload FROM faculty WHERE id = %s;", (faculty_id,))
        fac = cur.fetchone()
        if fac is None:
            raise NotFoundError(f"Faculty member {faculty_id} not found.")
        fac_data = decrypt_row(cipher, "faculty", faculty_id, fac["encrypted_payload"])

        if payload.max_consecutive_hours is not None:
            fac_data["max_consecutive_hours"] = int(payload.max_consecutive_hours)

        overrides_dict: dict[str, dict[str, float]] = {}
        for item in payload.overrides:
            if item.lecture_hours + item.lab_hours <= 0:
                continue
            overrides_dict[str(item.course_id)] = {
                "lecture_hours": round(float(item.lecture_hours), 2),
                "lab_hours": round(float(item.lab_hours), 2),
            }
        fac_data["course_hour_overrides"] = overrides_dict

        key_id, blob = encrypt_row(cipher, "faculty", faculty_id, fac_data)
        cur.execute(
            """
            UPDATE faculty
            SET encryption_key_id = %s, encrypted_payload = %s, updated_at = NOW()
            WHERE id = %s;
            """,
            (key_id, blob, faculty_id),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=get_active_term_id(cur),
            action="UPDATE_COURSE_HOURS",
            resource_type="faculty",
            resource_id=faculty_id,
            category="Faculty",
            description=(
                f"Updated LEC/LAB hour overrides ({len(overrides_dict)} subjects) and "
                f"max {fac_data.get('max_consecutive_hours', 6)}h straight limit for {fac_data.get('full_name', faculty_id)}"
            ),
        )
    return MessageResponse(message="Professor subject LEC/LAB hours and straight-hour limit saved.", scaffold=False)


@router.put("/{faculty_id}/preferences", response_model=MessageResponse, summary="Update faculty hard unavailability and ranked preferences")
def update_faculty_preferences(
    faculty_id: int,
    payload: FacultyPreferenceUpdate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute("SELECT id, encrypted_payload FROM faculty WHERE id = %s;", (faculty_id,))
        fac = cur.fetchone()
        if fac is None:
            raise NotFoundError(f"Faculty member {faculty_id} not found.")
        fac_data = decrypt_row(cipher, "faculty", faculty_id, fac["encrypted_payload"])

        term_id = payload.term_id or get_active_term_id(cur)
        hard_unavail = [
            {"day_index": s.day_index, "start_time": s.start_time}
            for s in payload.slots
            if s.level == "Unavailable"
        ]
        ranked_prefs = [
            {
                "day_index": s.day_index,
                "start_time": s.start_time,
                "level": s.level,
                "rank": s.rank or (idx + 1),
            }
            for idx, s in enumerate(payload.slots)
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
            (term_id, faculty_id),
        )
        existing = cur.fetchone()
        if existing:
            pid = int(existing["id"])
            key_id, blob = encrypt_row(cipher, "faculty_preferences", pid, enc_data)
            cur.execute(
                """
                UPDATE faculty_preferences
                SET submission_status = 'Submitted',
                    encryption_key_id = %s,
                    encrypted_payload = %s,
                    updated_at = NOW()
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
                (pid, term_id, faculty_id, key_id, blob),
            )

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="UPDATE_PREFERENCES",
            resource_type="faculty_preferences",
            resource_id=pid,
            category="Faculty",
            description=f"Saved encrypted availability preferences for {fac_data.get('full_name', faculty_id)}",
        )
    return MessageResponse(message="Faculty availability preferences saved.", scaffold=False)


class ChangeRequestReviewPayload(BaseModel):
    status: Literal["Approved", "Rejected"]
    review_notes: str | None = None


@router.get("/requests", summary="List all faculty change requests for admin/coordinator review")
def list_all_change_requests(
    _principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        cur.execute("SELECT id, encrypted_payload FROM faculty;")
        fac_map = {
            int(r["id"]): decrypt_row(cipher, "faculty", int(r["id"]), r["encrypted_payload"])
            for r in cur.fetchall()
        }
        cur.execute(
            """
            SELECT id, faculty_id, status, encrypted_payload, created_at
            FROM faculty_change_requests
            WHERE term_id = %s
            ORDER BY CASE WHEN status = 'Pending' THEN 0 ELSE 1 END, created_at DESC, id DESC;
            """,
            (term_id,),
        )
        rows = cur.fetchall()

    items: list[dict[str, Any]] = []
    for row in rows:
        rid = int(row["id"])
        fid = int(row["faculty_id"])
        data = decrypt_row(cipher, "faculty_change_requests", rid, row["encrypted_payload"])
        fac = fac_map.get(fid, {})
        items.append(
            {
                "id": rid,
                "faculty_id": fid,
                "faculty_name": str(fac.get("full_name", f"Faculty #{fid}")),
                "faculty_initials": str(fac.get("initials", "FA")),
                "status": str(row["status"]),
                "request_type": str(data.get("request_type", "Schedule adjustment")),
                "course_code": str(data.get("course_code", "")),
                "reason": str(data.get("reason", "")),
                "review_notes": str(data.get("review_notes", "")),
                "created_at": row["created_at"].isoformat(),
            }
        )
    return items


@router.post("/requests/{request_id}/review", response_model=MessageResponse, summary="Approve or reject a faculty change request")
def review_change_request(
    request_id: int,
    payload: ChangeRequestReviewPayload,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT fcr.id, fcr.term_id, fcr.faculty_id, fcr.encrypted_payload, f.user_id
            FROM faculty_change_requests fcr
            JOIN faculty f ON f.id = fcr.faculty_id
            WHERE fcr.id = %s;
            """,
            (request_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise NotFoundError(f"Faculty change request {request_id} not found.")

        data = decrypt_row(cipher, "faculty_change_requests", request_id, row["encrypted_payload"])
        data["review_notes"] = payload.review_notes or f"{payload.status} by {principal.display_name}"
        key_id, blob = encrypt_row(cipher, "faculty_change_requests", request_id, data)
        cur.execute(
            """
            UPDATE faculty_change_requests
            SET status = %s,
                reviewed_by = %s,
                encryption_key_id = %s,
                encrypted_payload = %s,
                updated_at = NOW()
            WHERE id = %s;
            """,
            (payload.status, principal.user_id, key_id, blob, request_id),
        )

        # Notify the faculty user if linked to a login account
        if row.get("user_id") is not None:
            nid = next_id(cur, "notifications")
            n_key, n_blob = encrypt_row(
                cipher,
                "notifications",
                nid,
                {
                    "subject": f"Change request {payload.status.lower()}",
                    "body": f"Your {data.get('request_type', 'schedule')} request was {payload.status.lower()} by {principal.display_name}.",
                },
            )
            cur.execute(
                """
                INSERT INTO notifications (
                    id, dedupe_key, recipient_user_id, channel, status,
                    sent_at, encryption_key_id, encrypted_payload
                )
                VALUES (%s, %s, %s, 'in_app', 'Sent', NOW(), %s, %s)
                ON CONFLICT (dedupe_key) DO NOTHING;
                """,
                (nid, f"req-review-{request_id}-{payload.status.lower()}", int(row["user_id"]), n_key, n_blob),
            )

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=int(row["term_id"]),
            action=f"{payload.status.upper()}_CHANGE_REQUEST",
            resource_type="faculty_change_request",
            resource_id=request_id,
            category="Faculty",
            description=f"{payload.status} faculty change request #{request_id} ({data.get('request_type', '')})",
        )
    return MessageResponse(message=f"Change request #{request_id} marked as {payload.status}.", scaffold=False)
