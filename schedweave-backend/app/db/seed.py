r"""Idempotent AES-256-GCM encrypted database seeder for SchedWeave (PRMSU Sta. Cruz).

Run from repository root:
    $env:PYTHONPATH = "schedweave-backend"
    .\.venv\Scripts\python.exe -m app.db.seed

All domain and personal fields are encrypted with AES-256-GCM bound to each
row's `(table, 'encrypted_payload', id)` AAD before hitting PostgreSQL.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import Any

import psycopg

from app.core.crypto import AES256GCMCipher, EncryptionContext, get_cipher
from app.db.connection import db_session
from app.db.migrations import apply_migrations

DEFAULT_DEV_PASSWORD = "SchedWeave!2026"
PBKDF2_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    """Hash a password using salted PBKDF2-HMAC-SHA256."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return (
        f"pbkdf2_sha256${PBKDF2_ITERATIONS}$"
        f"{base64.urlsafe_b64encode(salt).decode('ascii')}$"
        f"{base64.urlsafe_b64encode(digest).decode('ascii')}"
    )


def _sha256_json(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class EncryptedSeeder:
    """Helper wrapping row ID pre-allocation and AAD-bound AES-256-GCM encryption."""

    def __init__(
        self,
        cur: psycopg.Cursor[dict[str, Any]],
        cipher: AES256GCMCipher,
    ) -> None:
        self.cur = cur
        self.cipher = cipher

    def next_id(self, table: str) -> int:
        self.cur.execute("SELECT nextval(pg_get_serial_sequence(%s, 'id')) AS id;", (table,))
        row = self.cur.fetchone()
        assert row is not None
        return int(row["id"])

    def encrypt_row(self, table: str, record_id: int, payload: dict[str, Any]) -> tuple[str, bytes]:
        ctx = EncryptionContext(table=table, column="encrypted_payload", record_id=record_id)
        return self.cipher.active_key_id, self.cipher.encrypt_json(payload, context=ctx)

    def bidx(self, table: str, field: str, value: str) -> str:
        return self.cipher.blind_index(value, purpose=f"{table}.{field}")


def seed_database() -> dict[str, int]:
    """Ensure schema is migrated and populate idempotent encrypted seed records."""
    apply_migrations()
    cipher = get_cipher()
    counts: dict[str, int] = {}

    with db_session() as conn:
        with conn.cursor() as cur:
            s = EncryptedSeeder(cur, cipher)

            # 1. Departments
            departments_spec = [
                ("CCIT", "Information Technology & Computer Science", "College of Communication & Information Technology"),
                ("CABA", "Accountancy & Business Administration", "College of Accountancy & Business Administration"),
                ("GE", "General Education", "College of Arts & Sciences"),
            ]
            dept_ids: dict[str, int] = {}
            for code, name, college in departments_spec:
                code_idx = s.bidx("departments", "code", code)
                cur.execute("SELECT id FROM departments WHERE code_blind_idx = %s;", (code_idx,))
                existing = cur.fetchone()
                if existing:
                    dept_ids[code] = existing["id"]
                else:
                    row_id = s.next_id("departments")
                    key_id, blob = s.encrypt_row("departments", row_id, {"code": code, "name": name, "college": college})
                    cur.execute(
                        """
                        INSERT INTO departments (id, code_blind_idx, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, %s, %s);
                        """,
                        (row_id, code_idx, key_id, blob),
                    )
                    dept_ids[code] = row_id
            counts["departments"] = len(dept_ids)

            # 2. Users & Role Assignments (matching frontend config/roles.ts)
            users_spec = [
                ("admin@prmsu.edu.ph", "Admin Scheduler", "AS", "Administrator", None),
                ("coordinator@prmsu.edu.ph", "Program Coordinator", "MR", "Coordinator", "CCIT"),
                ("msantos@prmsu.edu.ph", "Dr. Maria Santos", "MS", "Faculty", "CCIT"),
                ("researcher@prmsu.edu.ph", "Benchmark Researcher", "RE", "Researcher", None),
            ]
            user_ids: dict[str, int] = {}
            for email, display_name, initials, role, dept_code in users_spec:
                email_idx = s.bidx("users", "email", email)
                subj_idx = s.bidx("users", "auth_subject", f"local:{email}")
                cur.execute("SELECT id FROM users WHERE email_blind_idx = %s;", (email_idx,))
                existing = cur.fetchone()
                if existing:
                    uid = existing["id"]
                else:
                    uid = s.next_id("users")
                    key_id, blob = s.encrypt_row(
                        "users",
                        uid,
                        {
                            "email": email,
                            "display_name": display_name,
                            "avatar_initials": initials,
                            "auth_subject": f"local:{email}",
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO users (
                            id, auth_subject_blind_idx, email_blind_idx,
                            password_hash, status, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, 'Active', %s, %s);
                        """,
                        (uid, subj_idx, email_idx, hash_password(DEFAULT_DEV_PASSWORD), key_id, blob),
                    )
                user_ids[email] = uid

                dept_id = dept_ids[dept_code] if dept_code else None
                cur.execute(
                    """
                    INSERT INTO role_assignments (user_id, role, department_id, granted_by)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (user_id, role, department_id) DO NOTHING;
                    """,
                    (uid, role, dept_id, user_ids["admin@prmsu.edu.ph"]),
                )
            counts["users"] = len(user_ids)

            # 3. Academic Terms & Teaching Days (matching frontend termsData.ts)
            terms_spec = [
                ("AY2026-2027-S1", "AY 2026-2027", "1st Semester", "2026-08-10", "2026-12-18", True, False),
                ("AY2025-2026-S2", "AY 2025-2026", "2nd Semester", "2026-01-12", "2026-05-22", False, True),
                ("SUMMER-2026", "Summer 2026", "Midyear", "2026-06-08", "2026-07-17", False, True),
            ]
            term_ids: dict[str, int] = {}
            for code, label, semester, start_date, end_date, is_active, is_archived in terms_spec:
                code_idx = s.bidx("terms", "code", code)
                cur.execute("SELECT id FROM terms WHERE code_blind_idx = %s;", (code_idx,))
                existing = cur.fetchone()
                if existing:
                    tid = existing["id"]
                else:
                    tid = s.next_id("terms")
                    key_id, blob = s.encrypt_row(
                        "terms",
                        tid,
                        {
                            "code": code,
                            "label": label,
                            "semester": semester,
                            "start_date": start_date,
                            "end_date": end_date,
                            "slot_granularity_minutes": 30,
                            "campus_hours": {"start": "08:00", "end": "17:00"},
                            "breaks": [{"label": "Lunch", "start": "12:00", "end": "13:00"}],
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO terms (
                            id, code_blind_idx, timezone, is_active, is_archived,
                            encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, 'Asia/Manila', %s, %s, %s, %s);
                        """,
                        (tid, code_idx, is_active, is_archived, key_id, blob),
                    )
                term_ids[code] = tid
            counts["terms"] = len(term_ids)

            active_term_id = term_ids["AY2026-2027-S1"]
            day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
            for day_index, day_name in enumerate(day_names):
                cur.execute(
                    "SELECT id FROM academic_days WHERE term_id = %s AND day_index = %s;",
                    (active_term_id, day_index),
                )
                if not cur.fetchone():
                    did = s.next_id("academic_days")
                    key_id, blob = s.encrypt_row(
                        "academic_days",
                        did,
                        {
                            "day_name": day_name,
                            "operating_windows": [{"start": "08:00", "end": "17:00"}],
                            "breaks": [{"start": "12:00", "end": "13:00"}],
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO academic_days (id, term_id, day_index, is_teaching_day, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, %s, TRUE, %s, %s);
                        """,
                        (did, active_term_id, day_index, key_id, blob),
                    )

            # 4. Programs (matching catalogData.ts)
            programs_spec = [
                ("BSIT", "Bachelor of Science in Information Technology", "CCIT", "Ready"),
                ("BSCS", "Bachelor of Science in Computer Science", "CCIT", "Ready"),
                ("BSA", "Bachelor of Science in Accountancy", "CABA", "Review"),
            ]
            program_ids: dict[str, int] = {}
            for code, name, dept_code, readiness in programs_spec:
                code_idx = s.bidx("programs", "code", code)
                cur.execute("SELECT id FROM programs WHERE code_blind_idx = %s;", (code_idx,))
                existing = cur.fetchone()
                if existing:
                    program_ids[code] = existing["id"]
                else:
                    pid = s.next_id("programs")
                    key_id, blob = s.encrypt_row(
                        "programs",
                        pid,
                        {"code": code, "name": name, "degree_level": "Undergraduate"},
                    )
                    cur.execute(
                        """
                        INSERT INTO programs (id, department_id, code_blind_idx, readiness_status, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, %s, %s, %s, %s);
                        """,
                        (pid, dept_ids[dept_code], code_idx, readiness, key_id, blob),
                    )
                    program_ids[code] = pid
            counts["programs"] = len(program_ids)

            # 5. Courses
            courses_spec = [
                ("IT 311", "Systems Analysis and Design", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("CS 214", "Data Structures and Algorithms", "CCIT", "BSCS", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("IT 325", "Web Systems and Technologies", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("GE 108", "Ethics", "GE", None, 3.0, 3.0, 0.0, "Lecture Room"),
                ("CS 221", "Information Management", "CCIT", "BSCS", 3.0, 2.0, 3.0, "Lecture Room"),
                ("IT 412", "Capstone Project 1", "CCIT", "BSIT", 3.0, 0.0, 3.0, "Flexible Space"),
                ("IT 213", "Platform Technologies", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
            ]
            course_ids: dict[str, int] = {}
            for code, title, dept_code, prog_code, units, lec_h, lab_h, room_type in courses_spec:
                code_idx = s.bidx("courses", "code", code)
                cur.execute("SELECT id FROM courses WHERE code_blind_idx = %s;", (code_idx,))
                existing = cur.fetchone()
                if existing:
                    course_ids[code] = existing["id"]
                else:
                    cid = s.next_id("courses")
                    key_id, blob = s.encrypt_row(
                        "courses",
                        cid,
                        {
                            "code": code,
                            "title": title,
                            "units": units,
                            "lecture_hours": lec_h,
                            "lab_hours": lab_h,
                            "required_room_type": room_type,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO courses (id, department_id, program_id, code_blind_idx, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, %s, %s, %s, %s);
                        """,
                        (
                            cid,
                            dept_ids[dept_code],
                            program_ids[prog_code] if prog_code else None,
                            code_idx,
                            key_id,
                            blob,
                        ),
                    )
                    course_ids[code] = cid
            counts["courses"] = len(course_ids)

            # 6. Sections (matching catalogData.ts & workspaceData.ts)
            sections_spec = [
                ("BSIT 1A", "BSIT", 1, 38),
                ("BSIT 2A", "BSIT", 2, 35),
                ("BSIT 3A", "BSIT", 3, 34),
                ("BSCS 2A", "BSCS", 2, 32),
                ("BSIT 4A", "BSIT", 4, 29),
            ]
            section_ids: dict[str, int] = {}
            for name, prog_code, year_level, size in sections_spec:
                name_idx = s.bidx("sections", "name", name)
                cur.execute(
                    "SELECT id FROM sections WHERE term_id = %s AND name_blind_idx = %s;",
                    (active_term_id, name_idx),
                )
                existing = cur.fetchone()
                if existing:
                    section_ids[name] = existing["id"]
                else:
                    sid = s.next_id("sections")
                    key_id, blob = s.encrypt_row(
                        "sections",
                        sid,
                        {
                            "name": name,
                            "expected_size": size,
                            "cohort_tags": [prog_code, f"Y{year_level}"],
                            "permitted_window": {"start": "08:00", "end": "17:00"},
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO sections (id, term_id, program_id, name_blind_idx, year_level, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, %s, %s, %s, %s, %s);
                        """,
                        (sid, active_term_id, program_ids[prog_code], name_idx, year_level, key_id, blob),
                    )
                    section_ids[name] = sid
            counts["sections"] = len(section_ids)

            # 7. Faculty, Qualifications & Encrypted Preferences
            faculty_spec = [
                ("EMP-001", "Dr. Maria Santos", "MS", "CCIT", "msantos@prmsu.edu.ph", 21.0, "Available", ["IT 311", "CS 221", "IT 325", "IT 412"]),
                ("EMP-002", "Prof. Angelo Reyes", "AR", "CCIT", None, 18.0, "Available", ["CS 214", "IT 412", "CS 221"]),
                ("EMP-003", "Prof. Liza Cruz", "LC", "CCIT", None, 18.0, "Limited", ["IT 325", "IT 213", "IT 311"]),
                ("EMP-004", "Dr. Jose Ramos", "JR", "GE", None, 18.0, "Available", ["GE 108"]),
                ("EMP-005", "Prof. Patricia Flores", "PF", "CCIT", None, 21.0, "Available", ["IT 311", "IT 325", "IT 213"]),
                ("EMP-006", "Prof. Carlo Garcia", "CG", "CABA", None, 18.0, "Available", ["GE 108", "CS 221"]),
                ("EMP-007", "Admin Scheduler", "AS", "CCIT", "admin@prmsu.edu.ph", 12.0, "Available", ["IT 311", "IT 412"]),
                ("EMP-008", "Program Coordinator", "MR", "CCIT", "coordinator@prmsu.edu.ph", 15.0, "Available", ["IT 325", "CS 221"]),
            ]
            faculty_ids: dict[str, int] = {}
            for emp_code, full_name, initials, dept_code, email, max_units, avail_status, quals in faculty_spec:
                emp_idx = s.bidx("faculty", "employee_code", emp_code)
                cur.execute("SELECT id FROM faculty WHERE employee_code_blind_idx = %s;", (emp_idx,))
                existing = cur.fetchone()
                if existing:
                    fid = existing["id"]
                else:
                    fid = s.next_id("faculty")
                    key_id, blob = s.encrypt_row(
                        "faculty",
                        fid,
                        {
                            "employee_code": emp_code,
                            "full_name": full_name,
                            "initials": initials,
                            "max_units": max_units,
                            "deloading_units": 0.0,
                            "max_consecutive_hours": 4,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO faculty (
                            id, user_id, department_id, employee_code_blind_idx,
                            employment_status, availability_status, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, 'FullTime', %s, %s, %s);
                        """,
                        (
                            fid,
                            user_ids[email] if email else None,
                            dept_ids[dept_code],
                            emp_idx,
                            avail_status,
                            key_id,
                            blob,
                        ),
                    )
                faculty_ids[full_name] = fid

                for course_code in quals:
                    cur.execute(
                        """
                        INSERT INTO faculty_qualifications (faculty_id, course_id, proficiency_level)
                        VALUES (%s, %s, 5)
                        ON CONFLICT (faculty_id, course_id) DO NOTHING;
                        """,
                        (fid, course_ids[course_code]),
                    )

                cur.execute(
                    "SELECT id FROM faculty_preferences WHERE term_id = %s AND faculty_id = %s;",
                    (active_term_id, fid),
                )
                if not cur.fetchone():
                    pref_id = s.next_id("faculty_preferences")
                    key_id, blob = s.encrypt_row(
                        "faculty_preferences",
                        pref_id,
                        {
                            "hard_unavailable_slots": [{"day_index": 4, "start_time": "16:00"}],
                            "ranked_slot_preferences": [
                                {"day_index": 0, "start_time": "08:00", "level": "Preferred", "rank": 1},
                                {"day_index": 2, "start_time": "08:00", "level": "Preferred", "rank": 2},
                            ],
                            "preferred_courses": quals[:2],
                            "comments": "Prefer morning blocks; no classes after 17:00.",
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO faculty_preferences (id, term_id, faculty_id, submission_status, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, %s, 'Submitted', %s, %s);
                        """,
                        (pref_id, active_term_id, fid, key_id, blob),
                    )
            counts["faculty"] = len(faculty_ids)

            # 8. Rooms
            rooms_spec = [
                ("ICT Lab 1", "Computer Laboratory", 40, "ICT Building", ["40 PCs", "Projector"]),
                ("ICT Lab 2", "Computer Laboratory", 35, "ICT Building", ["35 PCs", "Smart board"]),
                ("ICT 203", "Lecture Room", 45, "ICT Building", ["Projector", "AC"]),
                ("ICT 204", "Lecture Room", 45, "ICT Building", ["Projector", "AC"]),
                ("ACAD 302", "Lecture Room", 50, "Academic Building", ["Projector"]),
                ("Innovation Hub", "Flexible Space", 30, "Research Building", ["Collaboration pods"]),
            ]
            room_ids: dict[str, int] = {}
            for code, room_type, capacity, building, features in rooms_spec:
                code_idx = s.bidx("rooms", "code", code)
                cur.execute("SELECT id FROM rooms WHERE code_blind_idx = %s;", (code_idx,))
                existing = cur.fetchone()
                if existing:
                    room_ids[code] = existing["id"]
                else:
                    rid = s.next_id("rooms")
                    key_id, blob = s.encrypt_row(
                        "rooms",
                        rid,
                        {
                            "code": code,
                            "room_type": room_type,
                            "capacity": capacity,
                            "building": building,
                            "features": features,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO rooms (id, code_blind_idx, is_active, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, TRUE, %s, %s);
                        """,
                        (rid, code_idx, key_id, blob),
                    )
                    room_ids[code] = rid
            counts["rooms"] = len(room_ids)

            # 9. Approved Policy Snapshot & Rules (PRD §9.2-9.3 + constraintsData.ts)
            policy_rules_spec = [
                ("H01", "Mandatory meeting assignment", "Hard", False, None, "All offerings", "Each mandatory meeting is assigned exactly once."),
                ("H02", "Room time exclusivity", "Hard", False, None, "Physical rooms", "No overlapping physical meetings in the same room."),
                ("H03", "Faculty time conflict", "Hard", False, None, "All faculty", "No faculty member may have simultaneous assignments."),
                ("H04", "Section cohort conflict", "Hard", False, None, "All sections", "No section attends overlapping mandatory sessions."),
                ("H05", "Room suitability", "Hard", False, None, "Physical meetings", "Capacity, type, equipment, and modality must suit the event."),
                ("H06", "Faculty qualification & load", "Hard", False, None, "All faculty", "Faculty meets eligibility and maximum load limits."),
                ("H07", "Permitted teaching windows", "Hard", False, None, "Campus hours", "Respect approved contact hours, breaks, and campus windows."),
                ("H08", "Locked institutional events", "Hard", False, None, "Institutional locks", "Pinned classes and campus events remain fixed."),
                ("H09", "Connected lab/lecture continuity", "Hard", True, None, "Coupled courses", "Maintain declared lab/lecture continuation rules."),
                ("H10", "Shared/co-taught uniqueness", "Hard", False, None, "Merged sections", "Merged cohorts share a single logical event."),
                ("S02", "Faculty preferences", "Soft", True, 75, "Submitted preferences", "Minimize assignments outside ranked preferred windows."),
                ("S04", "Idle-time gaps", "Soft", True, 45, "Faculty and sections", "Reduce idle periods longer than 90 minutes."),
                ("S05", "Room movement", "Soft", True, 30, "Back-to-back classes", "Reduce unnecessary building changes."),
            ]
            policy_hash = _sha256_json(policy_rules_spec)
            cur.execute(
                "SELECT id FROM policies WHERE term_id = %s AND version_tag = 'POL-2026-1.4';",
                (active_term_id,),
            )
            existing_policy = cur.fetchone()
            if existing_policy:
                policy_id = existing_policy["id"]
            else:
                policy_id = s.next_id("policies")
                key_id, blob = s.encrypt_row(
                    "policies",
                    policy_id,
                    {
                        "description": "PRMSU Sta. Cruz baseline scheduling policy",
                        "preset_name": "Balanced Campus Default",
                        "approval_notes": "Approved by Office of the Dean (seed pilot).",
                    },
                )
                cur.execute(
                    """
                    INSERT INTO policies (
                        id, term_id, version_tag, policy_hash, status,
                        effective_date, approved_by, approved_at,
                        encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, 'POL-2026-1.4', %s, 'Approved', '2026-08-01', %s, NOW(), %s, %s);
                    """,
                    (policy_id, active_term_id, policy_hash, user_ids["admin@prmsu.edu.ph"], key_id, blob),
                )

            for rule_key, human_name, severity, is_relaxable, weight, scope, detail in policy_rules_spec:
                cur.execute(
                    "SELECT id FROM policy_rules WHERE policy_version_id = %s AND rule_key = %s;",
                    (policy_id, rule_key),
                )
                if not cur.fetchone():
                    pr_id = s.next_id("policy_rules")
                    key_id, blob = s.encrypt_row(
                        "policy_rules",
                        pr_id,
                        {"human_name": human_name, "scope": scope, "detail": detail},
                    )
                    cur.execute(
                        """
                        INSERT INTO policy_rules (
                            id, policy_version_id, rule_key, severity,
                            is_relaxable, is_enabled, weight, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, TRUE, %s, %s, %s);
                        """,
                        (pr_id, policy_id, rule_key, severity, is_relaxable, weight, key_id, blob),
                    )
            counts["policy_rules"] = len(policy_rules_spec)

            # 10. Offerings, Meeting Requirements, Sample Solver Run & Draft Schedule Events
            schedule_spec = [
                ("IT 311", "Systems Analysis", "BSIT 3A", "Dr. Maria Santos", "ICT 204", 0, 0, "08:00", "09:30", "blue"),
                ("CS 214", "Data Structures", "BSCS 2A", "Prof. Angelo Reyes", "ICT Lab 2", 0, 4, "10:00", "11:30", "teal"),
                ("IT 325", "Web Systems", "BSIT 3A", "Prof. Liza Cruz", "ICT Lab 1", 1, 2, "09:00", "10:30", "violet"),
                ("GE 108", "Ethics", "BSIT 2A", "Dr. Jose Ramos", "ACAD 302", 2, 0, "08:00", "09:30", "gold"),
                ("CS 221", "Information Management", "BSCS 2A", "Dr. Maria Santos", "ICT 203", 2, 6, "11:00", "12:00", "blue"),
                ("IT 412", "Capstone Project 1", "BSIT 4A", "Prof. Angelo Reyes", "Innovation Hub", 3, 10, "13:00", "15:00", "teal"),
                ("IT 213", "Platform Technologies", "BSIT 2A", "Prof. Liza Cruz", "ICT Lab 2", 4, 4, "10:00", "11:30", "violet"),
            ]
            offering_ids: dict[tuple[str, str], tuple[int, int]] = {}
            for course_code, _title, section_name, _fac, _room, _day, _slot, _st, _et, _color in schedule_spec:
                cid = course_ids[course_code]
                sid = section_ids[section_name]
                cur.execute(
                    "SELECT id FROM offerings WHERE term_id = %s AND course_id = %s AND section_id = %s;",
                    (active_term_id, cid, sid),
                )
                existing_off = cur.fetchone()
                if existing_off:
                    oid = existing_off["id"]
                else:
                    oid = s.next_id("offerings")
                    key_id, blob = s.encrypt_row(
                        "offerings",
                        oid,
                        {"course_code": course_code, "section_name": section_name, "enrollment_cap": 40},
                    )
                    cur.execute(
                        """
                        INSERT INTO offerings (id, term_id, course_id, section_id, modality, is_mandatory, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, %s, %s, 'Onsite', TRUE, %s, %s);
                        """,
                        (oid, active_term_id, cid, sid, key_id, blob),
                    )

                cur.execute("SELECT id FROM meeting_requirements WHERE offering_id = %s LIMIT 1;", (oid,))
                existing_mr = cur.fetchone()
                if existing_mr:
                    mrid = existing_mr["id"]
                else:
                    mrid = s.next_id("meeting_requirements")
                    key_id, blob = s.encrypt_row(
                        "meeting_requirements",
                        mrid,
                        {"same_faculty_required": True},
                    )
                    cur.execute(
                        """
                        INSERT INTO meeting_requirements (
                            id, offering_id, meeting_kind, weekly_count, duration_minutes,
                            modality, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, 'Combined', 1, 90, 'Onsite', %s, %s);
                        """,
                        (mrid, oid, key_id, blob),
                    )
                offering_ids[(course_code, section_name)] = (oid, mrid)
            counts["offerings"] = len(offering_ids)

            # Frozen Schedule Instance + Seed Solver Run + Draft Version + Events
            input_hash = _sha256_json({"term": "AY2026-2027-S1", "offerings": sorted(offering_ids.keys())})
            cur.execute(
                """
                SELECT id FROM schedule_instances
                WHERE term_id = %s AND policy_version_id = %s AND normalized_input_hash = %s;
                """,
                (active_term_id, policy_id, input_hash),
            )
            existing_inst = cur.fetchone()
            if existing_inst:
                instance_id = existing_inst["id"]
            else:
                instance_id = s.next_id("schedule_instances")
                key_id, blob = s.encrypt_row(
                    "schedule_instances",
                    instance_id,
                    {"term_code": "AY2026-2027-S1", "offering_count": len(offering_ids), "policy_tag": "POL-2026-1.4"},
                )
                cur.execute(
                    """
                    INSERT INTO schedule_instances (
                        id, term_id, policy_version_id, normalized_input_hash,
                        created_by, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s);
                    """,
                    (instance_id, active_term_id, policy_id, input_hash, user_ids["admin@prmsu.edu.ph"], key_id, blob),
                )

            cur.execute("SELECT id FROM solver_runs WHERE run_code = 'SW-0842';")
            existing_run = cur.fetchone()
            if existing_run:
                run_id = existing_run["id"]
            else:
                run_id = s.next_id("solver_runs")
                key_id, blob = s.encrypt_row(
                    "solver_runs",
                    run_id,
                    {
                        "termination_reason": "Seed pilot baseline run (0 hard conflicts)",
                        "objective_components": {"unassigned_count": 0, "total_soft_penalty": 1284.0},
                        "compute_profile": "8 vCPU · 16 GB",
                    },
                )
                cur.execute(
                    """
                    INSERT INTO solver_runs (
                        id, run_code, idempotency_key, term_id, instance_id, policy_version_id,
                        algorithm, status, seed, allocated_time_seconds, solver_version,
                        input_hash, policy_hash, validated_hard_conflicts, is_independently_validated,
                        created_by, started_at, completed_at, encryption_key_id, encrypted_payload
                    )
                    VALUES (
                        %s, 'SW-0842', 'seed-run-sw-0842', %s, %s, %s,
                        'joint_cpsat_alns', 'FEASIBLE', 42, 300, 'joint-v0.8.2',
                        %s, %s, 0, TRUE,
                        %s, NOW(), NOW(), %s, %s
                    );
                    """,
                    (run_id, active_term_id, instance_id, policy_id, input_hash, policy_hash, user_ids["admin@prmsu.edu.ph"], key_id, blob),
                )

            cur.execute("SELECT id FROM schedule_versions WHERE solver_run_id = %s LIMIT 1;", (run_id,))
            existing_ver = cur.fetchone()
            if existing_ver:
                version_id = existing_ver["id"]
            else:
                version_id = s.next_id("schedule_versions")
                key_id, blob = s.encrypt_row(
                    "schedule_versions",
                    version_id,
                    {"label": "AY 2026-2027 1st Sem · Seed Draft v1", "notes": "Encrypted pilot seed schedule"},
                )
                cur.execute(
                    """
                    INSERT INTO schedule_versions (
                        id, term_id, solver_run_id, state, revision, is_hard_validated,
                        created_by, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, 'Draft', 1, TRUE, %s, %s, %s);
                    """,
                    (version_id, active_term_id, run_id, user_ids["admin@prmsu.edu.ph"], key_id, blob),
                )

            cur.execute("SELECT COUNT(*) AS cnt FROM schedule_events WHERE version_id = %s;", (version_id,))
            if cur.fetchone()["cnt"] == 0:
                for course_code, title, section_name, fac_name, room_code, day_idx, start_slot, start_t, end_t, color in schedule_spec:
                    oid, mrid = offering_ids[(course_code, section_name)]
                    ev_id = s.next_id("schedule_events")
                    key_id, blob = s.encrypt_row(
                        "schedule_events",
                        ev_id,
                        {
                            "course_code": course_code,
                            "title": title,
                            "section": section_name,
                            "faculty_name": fac_name,
                            "room_code": room_code,
                            "start_time": start_t,
                            "end_time": end_t,
                            "color": color,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO schedule_events (
                            id, version_id, offering_id, meeting_requirement_id,
                            faculty_id, room_id, day_index, start_slot, duration_slots,
                            is_pinned, is_unassigned, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 3, FALSE, FALSE, %s, %s);
                        """,
                        (
                            ev_id,
                            version_id,
                            oid,
                            mrid,
                            faculty_ids[fac_name],
                            room_ids[room_code],
                            day_idx,
                            start_slot,
                            key_id,
                            blob,
                        ),
                    )
            counts["schedule_events"] = len(schedule_spec)

            # 11. Initial Audit Events (matching dashboardData.ts)
            cur.execute("SELECT COUNT(*) AS cnt FROM audit_events WHERE term_id = %s;", (active_term_id,))
            if cur.fetchone()["cnt"] == 0:
                audit_spec = [
                    ("coordinator@prmsu.edu.ph", "Maria Reyes", "MR", "Review", "SUBMIT_REVIEW", "schedule_version", str(version_id), "Submitted BSIT schedule for department review"),
                    ("admin@prmsu.edu.ph", "Admin Scheduler", "AS", "Policy", "APPROVE_POLICY", "policy", str(policy_id), "Approved policy snapshot POL-2026-1.4"),
                    ("admin@prmsu.edu.ph", "SchedWeave", "SW", "System", "VALIDATE_SCHEDULE", "solver_run", str(run_id), "Completed independent hard-constraint validation"),
                    ("msantos@prmsu.edu.ph", "Dr. Maria Santos", "MS", "Faculty", "UPDATE_PREFERENCES", "faculty_preferences", str(faculty_ids["Dr. Maria Santos"]), "Submitted encrypted faculty availability preferences"),
                ]
                prev_hash = "0" * 64
                for actor_email, actor_name, initials, category, action, res_type, res_id, desc in audit_spec:
                    aid = s.next_id("audit_events")
                    payload = {
                        "actor_name": actor_name,
                        "actor_initials": initials,
                        "category": category,
                        "description": desc,
                    }
                    new_hash = _sha256_json({"prev": prev_hash, "action": action, "res_id": res_id, "payload": payload})
                    key_id, blob = s.encrypt_row("audit_events", aid, payload)
                    cur.execute(
                        """
                        INSERT INTO audit_events (
                            id, term_id, actor_user_id, action, resource_type, resource_id,
                            outcome, old_hash, new_hash, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, 'Success', %s, %s, %s, %s);
                        """,
                        (aid, active_term_id, user_ids[actor_email], action, res_type, res_id, prev_hash, new_hash, key_id, blob),
                    )
                    prev_hash = new_hash
            counts["audit_events"] = 4

            # 12. Room Unavailability / Planned Closures
            cur.execute("SELECT COUNT(*) AS cnt FROM room_unavailability WHERE term_id = %s;", (active_term_id,))
            if cur.fetchone()["cnt"] == 0:
                ru_id = s.next_id("room_unavailability")
                key_id, blob = s.encrypt_row(
                    "room_unavailability",
                    ru_id,
                    {
                        "day_index": 2,
                        "start_time": "13:00",
                        "end_time": "17:00",
                        "date_range": {"start": "2026-08-17", "end": "2026-08-21"},
                        "reason": "Network infrastructure maintenance and laboratory rewiring.",
                    },
                )
                cur.execute(
                    """
                    INSERT INTO room_unavailability (
                        id, term_id, room_id, reason_kind, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, 'Maintenance', %s, %s);
                    """,
                    (ru_id, active_term_id, room_ids["ICT Lab 2"], key_id, blob),
                )
            counts["room_unavailability"] = 1

            # 13. Solver Run Metrics Trace (for Generation Monitor & Analytics Objective Trace)
            cur.execute("SELECT COUNT(*) AS cnt FROM run_metrics WHERE solver_run_id = %s;", (run_id,))
            if cur.fetchone()["cnt"] == 0:
                trace_spec = [
                    (1, 4.2, "cp_sat_initial", 2840.0, 2840.0, 0, "Input and policy hashes verified; CP-SAT initial feasible incumbent found"),
                    (18, 16.5, "room_bottleneck_destroy", 2520.0, 2520.0, 3, "Pre-solve sanity checks passed; reduced lab congestion"),
                    (42, 34.0, "faculty_load_rebalance", 2290.0, 2290.0, 4, "Balanced CCIT faculty contact loads"),
                    (68, 52.8, "gap_compaction_destroy", 2140.0, 2140.0, 2, "Reduced idle-time gaps across BSIT 3A"),
                    (96, 78.4, "preference_swap", 1910.0, 1910.0, 5, "Valid incumbent found · 0 hard conflicts"),
                    (124, 108.1, "section_day_spread", 1840.0, 1840.0, 2, "Smoothed section daily contact hours"),
                    (152, 138.6, "room_bottleneck_destroy", 1675.0, 1675.0, 4, "Eliminated building transition penalties"),
                    (180, 169.0, "preference_swap", 1612.0, 1612.0, 3, "Matched ranked morning slots for senior faculty"),
                    (208, 202.3, "faculty_load_rebalance", 1498.0, 1498.0, 4, "Improved MAD workload fairness metric"),
                    (236, 236.5, "gap_compaction_destroy", 1465.0, 1465.0, 2, "Compacted Wednesday schedule blocks"),
                    (260, 268.0, "room_bottleneck_destroy", 1392.0, 1392.0, 5, "New global best · reward 5"),
                    (284, 304.2, "preference_swap", 1344.0, 1344.0, 3, "Refined afternoon laboratory placements"),
                    (298, 342.7, "section_day_spread", 1318.0, 1318.0, 2, "Verified hard constraints across all sections"),
                    (306, 375.1, "room_bottleneck_destroy", 1296.0, 1296.0, 3, "Room bottleneck destroy improved incumbent by 1.7%"),
                    (312, 402.0, "final_validation", 1284.0, 1284.0, 5, "Independent hard-constraint validator confirmed 0 conflicts"),
                ]
                for it, elapsed, op, cand_obj, best_obj, reward, msg in trace_spec:
                    mid = s.next_id("run_metrics")
                    key_id, blob = s.encrypt_row(
                        "run_metrics",
                        mid,
                        {
                            "operator": op,
                            "candidate_obj": cand_obj,
                            "best_obj": best_obj,
                            "reward": reward,
                            "message": msg,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO run_metrics (
                            id, solver_run_id, iteration, elapsed_seconds, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s);
                        """,
                        (mid, run_id, it, elapsed, key_id, blob),
                    )
            counts["run_metrics"] = 15

            # 14. Published Baseline Schedule Version (so official/published comparison & repair baseline exist)
            cur.execute(
                "SELECT id FROM schedule_versions WHERE term_id = %s AND state = 'Published' LIMIT 1;",
                (active_term_id,),
            )
            pub_ver = cur.fetchone()
            if pub_ver:
                pub_version_id = int(pub_ver["id"])
            else:
                pub_version_id = s.next_id("schedule_versions")
                key_id, blob = s.encrypt_row(
                    "schedule_versions",
                    pub_version_id,
                    {"label": "AY 2026-2027 1st Sem · Published Baseline", "notes": "Baseline approved term schedule"},
                )
                cur.execute(
                    """
                    INSERT INTO schedule_versions (
                        id, term_id, solver_run_id, state, revision, is_hard_validated,
                        created_by, published_at, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, 'Published', 1, TRUE, %s, NOW(), %s, %s);
                    """,
                    (pub_version_id, active_term_id, run_id, user_ids["admin@prmsu.edu.ph"], key_id, blob),
                )
                for course_code, title, section_name, fac_name, room_code, day_idx, start_slot, start_t, end_t, color in schedule_spec:
                    oid, mrid = offering_ids[(course_code, section_name)]
                    ev_id = s.next_id("schedule_events")
                    key_id, blob = s.encrypt_row(
                        "schedule_events",
                        ev_id,
                        {
                            "course_code": course_code,
                            "title": title,
                            "section": section_name,
                            "faculty_name": fac_name,
                            "room_code": room_code,
                            "start_time": start_t,
                            "end_time": end_t,
                            "color": color,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO schedule_events (
                            id, version_id, offering_id, meeting_requirement_id,
                            faculty_id, room_id, day_index, start_slot, duration_slots,
                            is_pinned, is_unassigned, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 3, FALSE, FALSE, %s, %s);
                        """,
                        (
                            ev_id,
                            pub_version_id,
                            oid,
                            mrid,
                            faculty_ids[fac_name],
                            room_ids[room_code],
                            day_idx,
                            start_slot,
                            key_id,
                            blob,
                        ),
                    )
                cur.execute(
                    "UPDATE terms SET official_version_id = %s WHERE id = %s AND official_version_id IS NULL;",
                    (pub_version_id, active_term_id),
                )

            # 15. Department Review Record
            cur.execute("SELECT COUNT(*) AS cnt FROM reviews_approvals WHERE schedule_version_id = %s;", (version_id,))
            if cur.fetchone()["cnt"] == 0:
                ra_id = s.next_id("reviews_approvals")
                key_id, blob = s.encrypt_row(
                    "reviews_approvals",
                    ra_id,
                    {"reason": "CCIT department load and laboratory sequence verified.", "department_code": "CCIT"},
                )
                cur.execute(
                    """
                    INSERT INTO reviews_approvals (
                        id, schedule_version_id, department_id, action, actor_user_id,
                        encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, 'DepartmentApprove', %s, %s, %s);
                    """,
                    (ra_id, version_id, dept_ids["CCIT"], user_ids["coordinator@prmsu.edu.ph"], key_id, blob),
                )

            # 16. Faculty Change Requests (for Faculty Self-Service Portal)
            cur.execute("SELECT COUNT(*) AS cnt FROM faculty_change_requests WHERE term_id = %s;", (active_term_id,))
            if cur.fetchone()["cnt"] == 0:
                fcr_id = s.next_id("faculty_change_requests")
                key_id, blob = s.encrypt_row(
                    "faculty_change_requests",
                    fcr_id,
                    {
                        "request_type": "Time slot adjustment",
                        "course_code": "IT 311",
                        "reason": "Request to avoid Friday afternoon sessions due to department research advising.",
                        "submitted_label": "Seeded term request",
                    },
                )
                cur.execute(
                    """
                    INSERT INTO faculty_change_requests (
                        id, term_id, faculty_id, status, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, 'Pending', %s, %s);
                    """,
                    (fcr_id, active_term_id, faculty_ids["Dr. Maria Santos"], key_id, blob),
                )
            counts["faculty_change_requests"] = 1

            # 17. Seeded Infeasibility Diagnostics Snapshot
            cur.execute("SELECT COUNT(*) AS cnt FROM infeasibility_diagnostics WHERE term_id = %s;", (active_term_id,))
            if cur.fetchone()["cnt"] == 0:
                diag_id = s.next_id("infeasibility_diagnostics")
                key_id, blob = s.encrypt_row(
                    "infeasibility_diagnostics",
                    diag_id,
                    {
                        "headline": "Peak computer-laboratory pressure during mid-week morning slots",
                        "summary": "Under strict laboratory room-type matching and current maintenance closures, compatible ICT Lab slots approach full saturation.",
                        "confidence": "High",
                        "confidence_note": "Checked against frozen input snapshot and approved policy POL-2026-1.4",
                        "snapshot_code": f"SNAP-{active_term_id}-{instance_id:03d}",
                        "policy_tag": "POL-2026-1.4",
                        "conflict_rule_groups": [
                            {
                                "rule_key": "H05",
                                "human_name": "Room suitability",
                                "detail": "Computer laboratory courses require dedicated PC labs (ICT Lab 1 & ICT Lab 2) with sufficient capacity.",
                                "affected_count": 4,
                                "evidence_kind": "PRECHECK_BOUND",
                            },
                            {
                                "rule_key": "H07",
                                "human_name": "Permitted teaching windows",
                                "detail": "Section cohorts restrict teaching sessions to 08:00–17:00 excluding the 12:00–13:00 lunch block.",
                                "affected_count": 5,
                                "evidence_kind": "PRECHECK_BOUND",
                            },
                            {
                                "rule_key": "H08",
                                "human_name": "Locked institutional events",
                                "detail": "ICT Lab 2 has a scheduled Wednesday afternoon maintenance closure reducing available lab hours.",
                                "affected_count": 1,
                                "evidence_kind": "PROVEN_CORE",
                            },
                        ],
                        "candidate_relaxations": [
                            {
                                "title": "Open ICT Lab 1 on Wednesday 15:00–17:00",
                                "effect": "Adds 2 compatible computer-laboratory hours to absorb peak demand",
                                "impact": "Low institutional impact",
                                "requires_approval": True,
                            },
                            {
                                "title": "Reschedule ICT Lab 2 maintenance to Friday 15:00–17:00",
                                "effect": "Releases 4 mid-week compatible lab hours",
                                "impact": "Requires facilities office coordination",
                                "requires_approval": True,
                            },
                            {
                                "title": "Authorize hybrid lecture split for IT 311 / CS 214",
                                "effect": "Shifts 2 lecture hours from Computer Lab to Lecture Room",
                                "impact": "Requires department chair approval",
                                "requires_approval": True,
                            },
                        ],
                    },
                )
                cur.execute(
                    """
                    INSERT INTO infeasibility_diagnostics (
                        id, term_id, solver_run_id, diagnostic_status, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, 'PRECHECK_FAILED', %s, %s);
                    """,
                    (diag_id, active_term_id, run_id, key_id, blob),
                )
            counts["infeasibility_diagnostics"] = 1

            # 18. Seeded Benchmark Experiment & Paired-Seed Results (EXP-026)
            cur.execute("SELECT id FROM experiments WHERE term_id = %s LIMIT 1;", (active_term_id,))
            existing_exp = cur.fetchone()
            if existing_exp:
                exp_id = int(existing_exp["id"])
            else:
                exp_id = s.next_id("experiments")
                key_id, blob = s.encrypt_row(
                    "experiments",
                    exp_id,
                    {
                        "code": "EXP-026",
                        "name": "Matched algorithm comparison · PRMSU Sta. Cruz Pilot S1",
                        "experiment_code": "E1",
                        "dataset_label": "AY 2026-2027 · 1st Semester Pilot",
                        "snapshot_code": f"SNAP-{active_term_id}-{instance_id:03d}",
                        "policy_tag": "POL-2026-1.4",
                        "algorithms": [
                            "joint_cpsat_alns",
                            "joint_cpsat",
                            "phased_cpsat",
                            "plain_ga",
                        ],
                        "seeds": list(range(104729, 104739)),
                        "time_limit_seconds": 300,
                        "compute_profile": "8 vCPU · 16 GB",
                        "solver_version": "joint-v0.8.2",
                    },
                )
                cur.execute(
                    """
                    INSERT INTO experiments (
                        id, term_id, instance_id, code_commit_sha, status,
                        created_by, completed_at, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, '4e7b773', 'Completed', %s, NOW(), %s, %s);
                    """,
                    (exp_id, active_term_id, instance_id, user_ids["researcher@prmsu.edu.ph"], key_id, blob),
                )

            cur.execute("SELECT COUNT(*) AS cnt FROM benchmark_results WHERE experiment_id = %s;", (exp_id,))
            if cur.fetchone()["cnt"] == 0:
                bench_specs = [
                    ("joint_cpsat_alns", "Proposed condition D", True, 0, 1284.0, 402.0, 0),
                    ("joint_cpsat_alns", "Proposed condition D", True, 0, 1268.0, 396.0, 0),
                    ("joint_cpsat_alns", "Proposed condition D", True, 0, 1295.0, 410.0, 0),
                    ("joint_cpsat", "Required baseline", True, 0, 1472.0, 300.0, 0),
                    ("joint_cpsat", "Required baseline", True, 0, 1488.0, 300.0, 0),
                    ("joint_cpsat", "Required baseline", True, 0, 1456.0, 300.0, 0),
                    ("phased_cpsat", "Required baseline", True, 0, 1986.0, 300.0, 0),
                    ("phased_cpsat", "Required baseline", True, 0, 2012.0, 300.0, 0),
                    ("phased_cpsat", "Required baseline", False, 0, 2104.0, 300.0, 1),
                    ("plain_ga", "Required baseline", True, 2, 2341.0, 300.0, 0),
                    ("plain_ga", "Required baseline", False, 2, 2410.0, 300.0, 1),
                    ("plain_ga", "Required baseline", True, 1, 2298.0, 300.0, 0),
                ]
                for idx, (alg, role_label, feasible, conflicts, penalty, runtime, unassigned) in enumerate(bench_specs):
                    bid = s.next_id("benchmark_results")
                    key_id, blob = s.encrypt_row(
                        "benchmark_results",
                        bid,
                        {
                            "role_label": role_label,
                            "total_penalty": penalty,
                            "runtime_seconds": runtime,
                            "peak_ram_mb": 412 + idx * 8,
                            "unassigned_count": unassigned,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO benchmark_results (
                            id, experiment_id, solver_run_id, algorithm, paired_seed,
                            is_feasible, hard_conflicts, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        (bid, exp_id, run_id, alg, 104729 + (idx % 3), feasible, conflicts, key_id, blob),
                    )
            counts["benchmark_results"] = 12

            # 19. Seeded Notifications
            notif_specs = [
                ("seed-notif-admin-1", "admin@prmsu.edu.ph", version_id, "Policy POL-2026-1.4 active", "Approved scheduling policy snapshot is locked for AY 2026-2027 1st Semester."),
                ("seed-notif-coord-1", "coordinator@prmsu.edu.ph", version_id, "Draft schedule ready for review", "Solver run SW-0842 produced a conflict-free draft schedule."),
                ("seed-notif-fac-1", "msantos@prmsu.edu.ph", pub_version_id, "Published teaching load available", "Your AY 2026-2027 1st Semester timetable is ready in the Faculty Portal."),
            ]
            for dedupe_key, email, ver_id, subject, body in notif_specs:
                cur.execute("SELECT id FROM notifications WHERE dedupe_key = %s;", (dedupe_key,))
                if not cur.fetchone():
                    nid = s.next_id("notifications")
                    key_id, blob = s.encrypt_row("notifications", nid, {"subject": subject, "body": body})
                    cur.execute(
                        """
                        INSERT INTO notifications (
                            id, dedupe_key, recipient_user_id, schedule_version_id,
                            channel, status, sent_at, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, 'in_app', 'Sent', NOW(), %s, %s);
                        """,
                        (nid, dedupe_key, user_ids[email], ver_id, key_id, blob),
                    )
            counts["notifications"] = len(notif_specs)

    return counts


if __name__ == "__main__":
    summary = seed_database()
    print("Seeded encrypted PRMSU Sta. Cruz pilot data:", summary)
