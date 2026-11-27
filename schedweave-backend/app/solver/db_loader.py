"""Decrypts PostgreSQL term records into canonical immutable InstanceDTO snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.crypto import AES256GCMCipher
from app.services.db_helpers import decrypt_row, sha256_json, slot_from_time
from app.solver.dto import (
    FacultyDTO,
    InstanceDTO,
    MeetingRequirementDTO,
    PlacementDTO,
    RoomDTO,
)

COLOR_BY_ROOM_TYPE = {
    "Computer Laboratory": "teal",
    "Flexible Space": "violet",
    "Lecture Room": "blue",
}

DEFAULT_START_SLOTS: tuple[int, ...] = (0, 2, 4, 6, 10, 12, 14, 16)


def session_meeting_id(mr_id: int, session_index: int) -> int:
    """Stable meeting_id mapping: session 1 keeps `mr_id`; split sessions 2..k use `mr_id * 1000 + k`."""
    return mr_id if session_index <= 1 else (mr_id * 1000 + session_index)


@dataclass(frozen=True, slots=True)
class LoadedInstanceBundle:
    instance: InstanceDTO
    meeting_meta: dict[int, dict[str, Any]]
    room_meta: dict[int, dict[str, Any]]
    faculty_meta: dict[int, dict[str, Any]]


def load_term_instance(
    cur: Any,
    cipher: AES256GCMCipher,
    term_id: int,
    *,
    policy_id: int | None = None,
    input_hash: str = "",
    policy_hash: str = "",
    extra_closed_room_ids: set[int] | None = None,
    extra_unavailable_faculty_ids: set[int] | None = None,
    extra_blocked_days: set[int] | None = None,
    pinned_by_meeting_id: dict[int, tuple[int, int, int | None, int | None]] | None = None,
) -> LoadedInstanceBundle:
    """Hydrate a complete, decrypted, solver-ready `InstanceDTO` from PostgreSQL."""
    cur.execute("SELECT id, timezone, encrypted_payload FROM terms WHERE id = %s;", (term_id,))
    term_row = cur.fetchone()
    term_data = (
        decrypt_row(cipher, "terms", term_id, term_row["encrypted_payload"])
        if term_row
        else {}
    )
    timezone = str(term_row["timezone"]) if term_row else "Asia/Manila"
    granularity = int(term_data.get("slot_granularity_minutes", 30))

    cur.execute(
        "SELECT day_index FROM academic_days WHERE term_id = %s AND is_teaching_day = TRUE ORDER BY day_index ASC;",
        (term_id,),
    )
    teaching_days = tuple(int(r["day_index"]) for r in cur.fetchall()) or (0, 1, 2, 3, 4)
    if extra_blocked_days:
        filtered_days = tuple(d for d in teaching_days if d not in extra_blocked_days)
        teaching_days = filtered_days or teaching_days

    # Soft policy weights
    if policy_id is None:
        cur.execute(
            """
            SELECT id, policy_hash FROM policies
            WHERE term_id = %s
            ORDER BY CASE WHEN status = 'Approved' THEN 0 ELSE 1 END, id DESC
            LIMIT 1;
            """,
            (term_id,),
        )
        pol = cur.fetchone()
        if pol:
            policy_id = int(pol["id"])
            policy_hash = policy_hash or str(pol["policy_hash"])

    soft_weights: dict[str, int] = {"S02": 75, "S03": 60, "S04": 45, "S05": 30}
    if policy_id is not None:
        cur.execute(
            "SELECT rule_key, weight FROM policy_rules WHERE policy_version_id = %s AND severity = 'Soft' AND is_enabled = TRUE;",
            (policy_id,),
        )
        for r in cur.fetchall():
            if r.get("weight") is not None:
                soft_weights[str(r["rule_key"])] = int(r["weight"])

    # Courses & Sections
    cur.execute("SELECT id, encrypted_payload FROM courses;")
    courses = {
        int(r["id"]): decrypt_row(cipher, "courses", int(r["id"]), r["encrypted_payload"])
        for r in cur.fetchall()
    }
    cur.execute("SELECT id, encrypted_payload FROM sections WHERE term_id = %s;", (term_id,))
    sections = {
        int(r["id"]): decrypt_row(cipher, "sections", int(r["id"]), r["encrypted_payload"])
        for r in cur.fetchall()
    }

    # Rooms & Room Closures
    cur.execute("SELECT id, room_id, encrypted_payload FROM room_unavailability WHERE term_id = %s;", (term_id,))
    room_blocks: dict[int, set[tuple[int, int]]] = {}
    for ru in cur.fetchall():
        rid = int(ru["room_id"])
        rud = decrypt_row(cipher, "room_unavailability", int(ru["id"]), ru["encrypted_payload"])
        d_idx = rud.get("day_index")
        st_time = rud.get("start_time")
        en_time = rud.get("end_time")
        if d_idx is not None and st_time:
            s_slot = slot_from_time(str(st_time))
            e_slot = slot_from_time(str(en_time)) if en_time else s_slot + 4
            for sl in range(s_slot, max(s_slot + 1, e_slot)):
                room_blocks.setdefault(rid, set()).add((int(d_idx), sl))

    all_slots_blocked = frozenset((d, s) for d in range(7) for s in range(20))
    cur.execute("SELECT id, encrypted_payload FROM rooms WHERE is_active = TRUE ORDER BY id ASC;")
    room_dtos: list[RoomDTO] = []
    room_meta: dict[int, dict[str, Any]] = {}
    for r in cur.fetchall():
        rid = int(r["id"])
        rdata = decrypt_row(cipher, "rooms", rid, r["encrypted_payload"])
        blocked = (
            all_slots_blocked
            if extra_closed_room_ids and rid in extra_closed_room_ids
            else frozenset(room_blocks.get(rid, set()))
        )
        room_dtos.append(
            RoomDTO(
                room_id=rid,
                room_type=str(rdata.get("room_type", "Lecture Room")),
                capacity=int(rdata.get("capacity", 40)),
                building=str(rdata.get("building", "Main Building")),
                features=frozenset(str(f) for f in (rdata.get("features") or [])),
                blocked_slots=blocked,
                code=str(rdata.get("code", f"RM-{rid}")),
            )
        )
        room_meta[rid] = {
            "code": str(rdata.get("code", f"RM-{rid}")),
            "room_type": str(rdata.get("room_type", "Lecture Room")),
            "building": str(rdata.get("building", "Main Building")),
        }

    # Faculty, Qualifications & Preferences
    cur.execute("SELECT faculty_id, course_id FROM faculty_qualifications;")
    fac_quals: dict[int, set[int]] = {}
    for q in cur.fetchall():
        fac_quals.setdefault(int(q["faculty_id"]), set()).add(int(q["course_id"]))

    cur.execute("SELECT id, faculty_id, encrypted_payload FROM faculty_preferences WHERE term_id = %s;", (term_id,))
    fac_prefs: dict[int, dict[str, Any]] = {}
    for p in cur.fetchall():
        fac_prefs[int(p["faculty_id"])] = decrypt_row(cipher, "faculty_preferences", int(p["id"]), p["encrypted_payload"])

    cur.execute(
        "SELECT id, department_id, employment_status, encrypted_payload FROM faculty ORDER BY id ASC;"
    )
    faculty_dtos: list[FacultyDTO] = []
    faculty_meta: dict[int, dict[str, Any]] = {}
    for f in cur.fetchall():
        fid = int(f["id"])
        fdata = decrypt_row(cipher, "faculty", fid, f["encrypted_payload"])
        pref = fac_prefs.get(fid, {})
        unavail: set[tuple[int, int]] = set()
        if extra_unavailable_faculty_ids and fid in extra_unavailable_faculty_ids:
            unavail = set(all_slots_blocked)
        else:
            for s in pref.get("hard_unavailable_slots") or []:
                if isinstance(s, dict) and "day_index" in s and "start_time" in s:
                    unavail.add((int(s["day_index"]), slot_from_time(str(s["start_time"]))))

        disutilities: dict[tuple[int, int], int] = {}
        for s in pref.get("ranked_slot_preferences") or []:
            if isinstance(s, dict) and "day_index" in s and "start_time" in s:
                lvl = str(s.get("level", "Preferred"))
                key = (int(s["day_index"]), slot_from_time(str(s["start_time"])))
                if lvl == "Preferred":
                    disutilities[key] = 0
                elif lvl == "Available":
                    disutilities[key] = 2
                elif lvl == "Avoid":
                    disutilities[key] = 8

        raw_overrides = fdata.get("course_hour_overrides") or {}
        parsed_overrides: dict[int, tuple[float, float]] = {}
        if isinstance(raw_overrides, dict):
            for k_cid, pair in raw_overrides.items():
                try:
                    cid_int = int(k_cid)
                    if isinstance(pair, dict):
                        lh = float(pair.get("lecture_hours", 0.0))
                        labh = float(pair.get("lab_hours", 0.0))
                        parsed_overrides[cid_int] = (max(0.0, lh), max(0.0, labh))
                except (TypeError, ValueError):
                    continue

        faculty_dtos.append(
            FacultyDTO(
                faculty_id=fid,
                department_id=int(f["department_id"]),
                employment_status=str(f["employment_status"]),
                max_units=float(fdata.get("max_units", 18.0)),
                deloading_units=float(fdata.get("deloading_units", 0.0)),
                qualified_course_ids=frozenset(fac_quals.get(fid, set())),
                hard_unavailable_slots=frozenset(unavail),
                slot_disutilities=disutilities,
                full_name=str(fdata.get("full_name", f"Faculty #{fid}")),
                max_consecutive_hours=max(1, min(12, int(fdata.get("max_consecutive_hours", 9)))),
                course_hour_overrides=parsed_overrides,
            )
        )
        faculty_meta[fid] = {
            "full_name": str(fdata.get("full_name", f"Faculty #{fid}")),
            "initials": str(fdata.get("initials", "FA")),
            "course_hour_overrides": parsed_overrides,
        }

    # Offerings & Meeting Requirements (expanding weekly_count into distinct coupled session DTOs)
    cur.execute(
        """
        SELECT o.id AS offering_id, o.course_id, o.section_id, o.modality, o.is_mandatory,
               mr.id AS mr_id, mr.meeting_kind, mr.weekly_count, mr.duration_minutes,
               mr.modality AS mr_modality, mr.encrypted_payload AS mr_payload
        FROM offerings o
        LEFT JOIN meeting_requirements mr ON mr.offering_id = o.id
        WHERE o.term_id = %s
        ORDER BY o.id ASC, mr.id ASC;
        """,
        (term_id,),
    )
    raw_rows = cur.fetchall()

    # Count total sessions per offering so faculty units are split evenly without double-counting
    sessions_per_offering: dict[int, int] = {}
    for row in raw_rows:
        oid = int(row["offering_id"])
        wc = max(1, int(row.get("weekly_count") or 1))
        sessions_per_offering[oid] = sessions_per_offering.get(oid, 0) + wc

    meeting_dtos: list[MeetingRequirementDTO] = []
    meeting_meta: dict[int, dict[str, Any]] = {}

    for row in raw_rows:
        oid = int(row["offering_id"])
        base_mrid = int(row["mr_id"]) if row.get("mr_id") is not None else oid
        cid = int(row["course_id"])
        sid = int(row["section_id"])
        course = courses.get(cid, {"code": f"CRS-{cid}", "title": "Course", "units": 3.0, "required_room_type": "Lecture Room"})
        section = sections.get(sid, {"name": f"SEC-{sid}", "expected_size": 35})

        mr_data: dict[str, Any] = {}
        if row.get("mr_id") is not None and row.get("mr_payload") is not None:
            mr_data = decrypt_row(cipher, "meeting_requirements", base_mrid, row["mr_payload"])

        weekly_count = max(1, min(5, int(row.get("weekly_count") or 1)))
        lec_h = float(course.get("lecture_hours", 0.0))
        lab_h = float(course.get("lab_hours", 0.0))
        default_total_min = round((lec_h + lab_h) * 60 / weekly_count) if (lec_h + lab_h) > 0 else 90
        dur_min = int(row.get("duration_minutes") or default_total_min)
        dur_slots = max(1, min(18, round(dur_min / max(15, granularity))))
        req_room_type = str(mr_data.get("required_room_type") or course.get("required_room_type", "Lecture Room"))
        same_fac_req = bool(mr_data.get("same_faculty_required", True))
        c_code = str(course.get("code", f"CRS-{cid}"))
        color = "gold" if c_code.startswith("GE") else COLOR_BY_ROOM_TYPE.get(req_room_type, "blue")
        total_off_sessions = max(1, sessions_per_offering.get(oid, weekly_count))
        per_session_units = float(course.get("units", 3.0)) / total_off_sessions

        for session_idx in range(1, weekly_count + 1):
            mid = session_meeting_id(base_mrid, session_idx)
            pinned_p = pinned_by_meeting_id.get(mid) if pinned_by_meeting_id else None
            meeting_dtos.append(
                MeetingRequirementDTO(
                    meeting_id=mid,
                    offering_id=oid,
                    course_id=cid,
                    section_ids=(sid,),
                    duration_slots=dur_slots,
                    modality=str(row.get("mr_modality") or row.get("modality") or "Onsite"),
                    required_room_type=req_room_type,
                    expected_size=int(section.get("expected_size", 35)),
                    is_mandatory=bool(row.get("is_mandatory", True)),
                    is_pinned=pinned_p is not None,
                    pinned_placement=pinned_p,
                    units=per_session_units,
                    course_code=c_code,
                    section_label=str(section.get("name", f"SEC-{sid}")),
                    meeting_kind=str(row.get("meeting_kind") or "Combined"),
                    default_lecture_hours=lec_h,
                    default_lab_hours=lab_h,
                    weekly_count=weekly_count,
                    session_index=session_idx,
                    same_faculty_required=same_fac_req,
                )
            )
            meeting_meta[mid] = {
                "offering_id": oid,
                "mr_id": row.get("mr_id"),
                "course_id": cid,
                "course_code": c_code,
                "title": str(course.get("title", c_code)),
                "section": str(section.get("name", f"SEC-{sid}")),
                "color": color,
                "duration_slots": dur_slots,
                "meeting_kind": str(row.get("meeting_kind") or "Combined"),
                "default_lecture_hours": lec_h,
                "default_lab_hours": lab_h,
                "weekly_count": weekly_count,
                "session_index": session_idx,
            }

    computed_input_hash = input_hash or sha256_json(
        {"term_id": term_id, "meetings": [m.meeting_id for m in meeting_dtos], "rooms": [r.room_id for r in room_dtos]}
    )
    computed_policy_hash = policy_hash or sha256_json(soft_weights)

    instance = InstanceDTO(
        term_id=term_id,
        timezone=timezone,
        input_hash=computed_input_hash,
        policy_hash=computed_policy_hash,
        slot_granularity_minutes=granularity,
        teaching_days=teaching_days,
        slots_per_day=18,
        meetings=tuple(meeting_dtos),
        faculty=tuple(faculty_dtos),
        rooms=tuple(room_dtos),
        soft_weights=soft_weights,
        allowed_start_slots=DEFAULT_START_SLOTS,
    )
    return LoadedInstanceBundle(
        instance=instance,
        meeting_meta=meeting_meta,
        room_meta=room_meta,
        faculty_meta=faculty_meta,
    )


def load_version_placements(cur: Any, version_id: int) -> tuple[PlacementDTO, ...]:
    """Read a schedule_versions's schedule_events as canonical PlacementDTOs."""
    cur.execute(
        """
        SELECT id, offering_id, meeting_requirement_id, faculty_id, room_id,
               day_index, start_slot, is_unassigned
        FROM schedule_events
        WHERE version_id = %s
        ORDER BY id ASC;
        """,
        (version_id,),
    )
    placements: list[PlacementDTO] = []
    seen_mr_counts: dict[int, int] = {}
    for row in cur.fetchall():
        base_mid = int(row["meeting_requirement_id"] or row["offering_id"] or row["id"])
        session_idx = seen_mr_counts.get(base_mid, 0) + 1
        seen_mr_counts[base_mid] = session_idx
        mid = session_meeting_id(base_mid, session_idx)
        placements.append(
            PlacementDTO(
                meeting_id=mid,
                day_index=int(row["day_index"]) if row.get("day_index") is not None else None,
                start_slot=int(row["start_slot"]) if row.get("start_slot") is not None else None,
                room_id=int(row["room_id"]) if row.get("room_id") is not None else None,
                faculty_id=int(row["faculty_id"]) if row.get("faculty_id") is not None else None,
                is_unassigned=bool(row["is_unassigned"]),
            )
        )
    return tuple(placements)
