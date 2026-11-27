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
from app.services.db_helpers import end_time_from_start, time_from_slot
from app.solver.alns import ALNSConfig, AdaptiveALNSImprover
from app.solver.db_loader import load_term_instance
from app.solver.dto import SolverStatus, resolve_meeting_hours_and_slots
from app.solver.model_builder import JointCPSATModelBuilder
from app.solver.validator import IndependentScheduleValidator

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

            # 5. Courses (PRMSU Sta. Cruz CCIT, CABA & GE curriculum)
            courses_spec = [
                ("IT 101", "Introduction to Computing", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("IT 102", "Computer Programming 1", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("IT 211", "Object-Oriented Programming", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("IT 213", "Platform Technologies", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("IT 311", "Systems Analysis and Design", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("IT 312", "Networking 1", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("IT 325", "Web Systems and Technologies", "CCIT", "BSIT", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("IT 411", "Information Assurance and Security", "CCIT", "BSIT", 3.0, 3.0, 0.0, "Lecture Room"),
                ("IT 412", "Capstone Project 1", "CCIT", "BSIT", 3.0, 1.0, 5.0, "Flexible Space"),
                ("IT 413", "Systems Integration Practicum Lab", "CCIT", "BSIT", 3.0, 1.0, 7.0, "Flexible Space"),
                ("CS 211", "Discrete Structures 2", "CCIT", "BSCS", 3.0, 3.0, 0.0, "Lecture Room"),
                ("CS 214", "Data Structures and Algorithms", "CCIT", "BSCS", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("CS 215", "Operating Systems", "CCIT", "BSCS", 3.0, 2.0, 3.0, "Computer Laboratory"),
                ("CS 221", "Information Management", "CCIT", "BSCS", 3.0, 2.0, 3.0, "Lecture Room"),
                ("ACC 201", "Intermediate Accounting 1", "CABA", "BSA", 3.0, 3.0, 0.0, "Lecture Room"),
                ("ACC 202", "Cost Accounting and Control", "CABA", "BSA", 3.0, 3.0, 0.0, "Lecture Room"),
                ("BA 201", "Business Law and Obligations", "CABA", "BSA", 3.0, 3.0, 0.0, "Lecture Room"),
                ("GE 104", "Mathematics in the Modern World", "GE", None, 3.0, 3.0, 0.0, "Lecture Room"),
                ("GE 105", "Purposive Communication", "GE", None, 3.0, 3.0, 0.0, "Lecture Room"),
                ("GE 108", "Ethics", "GE", None, 3.0, 3.0, 0.0, "Lecture Room"),
                ("PE 101", "PATHFit 1 — Movement Competency", "GE", None, 2.0, 2.0, 0.0, "Lecture Room"),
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

            # 6. Sections (representing BSIT, BSCS, and BSA cohorts)
            sections_spec = [
                ("BSIT 1A", "BSIT", 1, 38),
                ("BSIT 2A", "BSIT", 2, 35),
                ("BSIT 3A", "BSIT", 3, 34),
                ("BSCS 2A", "BSCS", 2, 32),
                ("BSIT 4A", "BSIT", 4, 29),
                ("BSA 2A", "BSA", 2, 40),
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

            # 7. Faculty, Qualifications, Per-Subject LEC/LAB Overrides & Varied Preferences
            # Realistic professor-specific LEC/LAB hour overrides (demonstrating changeable LEC/LAB per prof & 3-8h straight blocks)
            prof_hour_overrides_by_emp: dict[str, dict[str, tuple[float, float]]] = {
                "EMP-001": {"IT 311": (2.0, 3.0), "IT 412": (1.0, 6.0), "IT 413": (1.0, 7.0)},  # 5h, 7h straight, 8h straight
                "EMP-002": {"CS 214": (2.0, 3.0), "IT 412": (2.0, 4.0), "IT 413": (2.0, 6.0)},  # 5h, 6h straight, 8h straight
                "EMP-003": {"IT 311": (3.0, 1.0), "IT 325": (2.0, 2.0)},  # 4h straight blocks
                "EMP-005": {"IT 311": (1.0, 4.0), "IT 211": (2.0, 3.0)},  # lab-heavy 5h straight
                "EMP-009": {"IT 312": (2.0, 4.0), "CS 215": (2.0, 3.0)},  # 6h networking lab, 5h OS
                "EMP-012": {"IT 101": (1.5, 2.5), "IT 102": (1.0, 3.0)},  # 4h part-time lab blocks
            }
            prof_max_consec_by_emp: dict[str, int] = {
                "EMP-001": 9,
                "EMP-002": 9,
                "EMP-003": 6,
                "EMP-004": 6,
                "EMP-005": 6,
                "EMP-006": 6,
                "EMP-007": 9,
                "EMP-008": 6,
                "EMP-009": 6,
                "EMP-010": 6,
                "EMP-011": 6,
                "EMP-012": 6,
            }
            # Tuple: (emp_code, full_name, initials, dept, email, emp_status, max_units, deloading, avail_status, quals, hard_unavail, ranked_prefs, comment)
            faculty_spec = [
                (
                    "EMP-001", "Dr. Maria Santos", "MS", "CCIT", "msantos@prmsu.edu.ph", "FullTime", 21.0, 3.0, "Available",
                    ["IT 311", "CS 221", "IT 325", "IT 412", "IT 413", "IT 411"],
                    [{"day_index": 4, "start_time": "15:00"}, {"day_index": 4, "start_time": "16:00"}],
                    [
                        {"day_index": 0, "start_time": "08:00", "level": "Preferred", "rank": 1},
                        {"day_index": 0, "start_time": "10:00", "level": "Preferred", "rank": 2},
                        {"day_index": 2, "start_time": "08:00", "level": "Preferred", "rank": 3},
                        {"day_index": 3, "start_time": "09:00", "level": "Preferred", "rank": 4},
                        {"day_index": 4, "start_time": "13:00", "level": "Avoid", "rank": 5},
                        {"day_index": 4, "start_time": "14:00", "level": "Avoid", "rank": 6},
                    ],
                    "Prefer Mon/Wed/Thu morning blocks; Friday afternoon reserved for research advising.",
                ),
                (
                    "EMP-002", "Prof. Angelo Reyes", "AR", "CCIT", None, "FullTime", 18.0, 0.0, "Available",
                    ["CS 214", "IT 412", "IT 413", "CS 221", "CS 211", "CS 215"],
                    [{"day_index": 0, "start_time": "15:00"}],
                    [
                        {"day_index": 1, "start_time": "08:00", "level": "Preferred", "rank": 1},
                        {"day_index": 1, "start_time": "10:00", "level": "Preferred", "rank": 2},
                        {"day_index": 3, "start_time": "08:00", "level": "Preferred", "rank": 3},
                        {"day_index": 3, "start_time": "13:00", "level": "Preferred", "rank": 4},
                        {"day_index": 0, "start_time": "08:00", "level": "Avoid", "rank": 5},
                    ],
                    "Prefer Tuesday/Thursday schedule for CS major labs and lectures.",
                ),
                (
                    "EMP-003", "Prof. Liza Cruz", "LC", "CCIT", None, "FullTime", 18.0, 0.0, "Limited",
                    ["IT 325", "IT 213", "IT 311", "IT 211", "IT 102"],
                    [{"day_index": 2, "start_time": "08:00"}, {"day_index": 4, "start_time": "16:00"}],
                    [
                        {"day_index": 1, "start_time": "09:00", "level": "Preferred", "rank": 1},
                        {"day_index": 1, "start_time": "13:00", "level": "Preferred", "rank": 2},
                        {"day_index": 3, "start_time": "10:00", "level": "Preferred", "rank": 3},
                        {"day_index": 4, "start_time": "09:00", "level": "Preferred", "rank": 4},
                        {"day_index": 0, "start_time": "08:00", "level": "Avoid", "rank": 5},
                    ],
                    "Unavailable Wednesday early morning; prefer mid-morning and early afternoon labs.",
                ),
                (
                    "EMP-004", "Dr. Jose Ramos", "JR", "GE", None, "FullTime", 18.0, 0.0, "Available",
                    ["GE 108", "GE 105", "GE 104", "PE 101"],
                    [{"day_index": 1, "start_time": "15:00"}],
                    [
                        {"day_index": 0, "start_time": "09:00", "level": "Preferred", "rank": 1},
                        {"day_index": 2, "start_time": "09:00", "level": "Preferred", "rank": 2},
                        {"day_index": 3, "start_time": "11:00", "level": "Preferred", "rank": 3},
                        {"day_index": 4, "start_time": "09:00", "level": "Preferred", "rank": 4},
                        {"day_index": 3, "start_time": "15:00", "level": "Avoid", "rank": 5},
                    ],
                    "Prefer MWF mid-morning GE blocks across Academic Building rooms.",
                ),
                (
                    "EMP-005", "Prof. Patricia Flores", "PF", "CCIT", None, "FullTime", 21.0, 0.0, "Available",
                    ["IT 311", "IT 325", "IT 213", "IT 101", "IT 211"],
                    [{"day_index": 3, "start_time": "08:00"}],
                    [
                        {"day_index": 0, "start_time": "10:00", "level": "Preferred", "rank": 1},
                        {"day_index": 0, "start_time": "13:00", "level": "Preferred", "rank": 2},
                        {"day_index": 2, "start_time": "10:00", "level": "Preferred", "rank": 3},
                        {"day_index": 4, "start_time": "10:00", "level": "Preferred", "rank": 4},
                        {"day_index": 4, "start_time": "14:00", "level": "Preferred", "rank": 5},
                    ],
                    "Prefer late-morning and early-afternoon blocks on MWF.",
                ),
                (
                    "EMP-006", "Prof. Carlo Garcia", "CG", "CABA", None, "FullTime", 18.0, 0.0, "Available",
                    ["GE 108", "CS 221", "ACC 201", "BA 201"],
                    [{"day_index": 4, "start_time": "14:00"}, {"day_index": 4, "start_time": "15:00"}],
                    [
                        {"day_index": 0, "start_time": "08:00", "level": "Preferred", "rank": 1},
                        {"day_index": 1, "start_time": "10:00", "level": "Preferred", "rank": 2},
                        {"day_index": 3, "start_time": "08:00", "level": "Preferred", "rank": 3},
                        {"day_index": 3, "start_time": "14:00", "level": "Preferred", "rank": 4},
                    ],
                    "Available Mon–Thu; Friday afternoon reserved for CABA accreditation committee.",
                ),
                (
                    "EMP-007", "Admin Scheduler", "AS", "CCIT", "admin@prmsu.edu.ph", "FullTime", 12.0, 6.0, "Available",
                    ["IT 311", "IT 412", "IT 411"],
                    [
                        {"day_index": 0, "start_time": "08:00"},
                        {"day_index": 0, "start_time": "09:00"},
                        {"day_index": 0, "start_time": "10:00"},
                    ],
                    [
                        {"day_index": 3, "start_time": "13:00", "level": "Preferred", "rank": 1},
                        {"day_index": 4, "start_time": "10:00", "level": "Preferred", "rank": 2},
                    ],
                    "6-unit administrative deloading; unavailable Monday morning for executive meetings.",
                ),
                (
                    "EMP-008", "Program Coordinator", "MR", "CCIT", "coordinator@prmsu.edu.ph", "FullTime", 15.0, 3.0, "Available",
                    ["IT 325", "CS 221", "IT 411", "IT 101"],
                    [{"day_index": 0, "start_time": "13:00"}, {"day_index": 0, "start_time": "14:00"}],
                    [
                        {"day_index": 1, "start_time": "10:00", "level": "Preferred", "rank": 1},
                        {"day_index": 2, "start_time": "13:00", "level": "Preferred", "rank": 2},
                        {"day_index": 3, "start_time": "14:00", "level": "Preferred", "rank": 3},
                    ],
                    "3-unit coordinator deloading; Monday afternoons reserved for student advising.",
                ),
                (
                    "EMP-009", "Engr. Marco Villanueva", "MV", "CCIT", None, "FullTime", 18.0, 0.0, "Available",
                    ["IT 101", "IT 102", "IT 312", "CS 215", "IT 213"],
                    [{"day_index": 4, "start_time": "08:00"}],
                    [
                        {"day_index": 0, "start_time": "13:00", "level": "Preferred", "rank": 1},
                        {"day_index": 1, "start_time": "14:00", "level": "Preferred", "rank": 2},
                        {"day_index": 2, "start_time": "13:00", "level": "Preferred", "rank": 3},
                        {"day_index": 3, "start_time": "14:00", "level": "Preferred", "rank": 4},
                        {"day_index": 0, "start_time": "08:00", "level": "Avoid", "rank": 5},
                    ],
                    "Prefer afternoon laboratory blocks for networking and systems courses.",
                ),
                (
                    "EMP-010", "Prof. Hannah Bautista", "HB", "CABA", None, "FullTime", 18.0, 0.0, "Available",
                    ["ACC 201", "ACC 202", "BA 201"],
                    [{"day_index": 2, "start_time": "15:00"}],
                    [
                        {"day_index": 1, "start_time": "09:00", "level": "Preferred", "rank": 1},
                        {"day_index": 1, "start_time": "11:00", "level": "Preferred", "rank": 2},
                        {"day_index": 3, "start_time": "11:00", "level": "Preferred", "rank": 3},
                        {"day_index": 4, "start_time": "08:00", "level": "Preferred", "rank": 4},
                        {"day_index": 4, "start_time": "10:00", "level": "Preferred", "rank": 5},
                    ],
                    "Prefer Tuesday/Thursday/Friday morning accounting lectures in Business Building.",
                ),
                (
                    "EMP-011", "Prof. Rafael Mendoza", "RM", "GE", None, "FullTime", 18.0, 0.0, "Available",
                    ["GE 104", "GE 105", "GE 108", "CS 211", "PE 101"],
                    [{"day_index": 4, "start_time": "13:00"}],
                    [
                        {"day_index": 0, "start_time": "11:00", "level": "Preferred", "rank": 1},
                        {"day_index": 1, "start_time": "13:00", "level": "Preferred", "rank": 2},
                        {"day_index": 3, "start_time": "10:00", "level": "Preferred", "rank": 3},
                        {"day_index": 3, "start_time": "13:00", "level": "Preferred", "rank": 4},
                        {"day_index": 4, "start_time": "10:00", "level": "Preferred", "rank": 5},
                    ],
                    "Prefer midday and early afternoon blocks for Mathematics and Communication.",
                ),
                (
                    "EMP-012", "Inst. Bianca Soriano", "BS", "CCIT", None, "PartTime", 12.0, 0.0, "Limited",
                    ["IT 101", "IT 102", "IT 211", "IT 325"],
                    [
                        {"day_index": 0, "start_time": "08:00"},
                        {"day_index": 0, "start_time": "09:00"},
                        {"day_index": 1, "start_time": "08:00"},
                        {"day_index": 1, "start_time": "09:00"},
                    ],
                    [
                        {"day_index": 2, "start_time": "14:00", "level": "Preferred", "rank": 1},
                        {"day_index": 3, "start_time": "14:00", "level": "Preferred", "rank": 2},
                        {"day_index": 4, "start_time": "13:00", "level": "Preferred", "rank": 3},
                        {"day_index": 4, "start_time": "15:00", "level": "Preferred", "rank": 4},
                    ],
                    "Part-time industry lecturer; available mainly Wednesday–Friday afternoons.",
                ),
            ]
            faculty_ids: dict[str, int] = {}
            for (
                emp_code, full_name, initials, dept_code, email, emp_status,
                max_units, deloading_units, avail_status, quals, hard_unavail, ranked_prefs, comment,
            ) in faculty_spec:
                emp_idx = s.bidx("faculty", "employee_code", emp_code)
                cur.execute("SELECT id FROM faculty WHERE employee_code_blind_idx = %s;", (emp_idx,))
                existing = cur.fetchone()
                raw_emp_overrides = prof_hour_overrides_by_emp.get(emp_code, {})
                enc_overrides = {
                    str(course_ids[c_code]): {"lecture_hours": lh, "lab_hours": labh}
                    for c_code, (lh, labh) in raw_emp_overrides.items()
                    if c_code in course_ids
                }
                fac_payload = {
                    "employee_code": emp_code,
                    "full_name": full_name,
                    "initials": initials,
                    "max_units": max_units,
                    "deloading_units": deloading_units,
                    "max_consecutive_hours": prof_max_consec_by_emp.get(emp_code, 6),
                    "course_hour_overrides": enc_overrides,
                }
                if existing:
                    fid = existing["id"]
                    key_id, blob = s.encrypt_row("faculty", fid, fac_payload)
                    cur.execute(
                        """
                        UPDATE faculty
                        SET employment_status = %s, availability_status = %s,
                            encryption_key_id = %s, encrypted_payload = %s
                        WHERE id = %s;
                        """,
                        (emp_status, avail_status, key_id, blob, fid),
                    )
                else:
                    fid = s.next_id("faculty")
                    key_id, blob = s.encrypt_row("faculty", fid, fac_payload)
                    cur.execute(
                        """
                        INSERT INTO faculty (
                            id, user_id, department_id, employee_code_blind_idx,
                            employment_status, availability_status, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        (
                            fid,
                            user_ids[email] if email else None,
                            dept_ids[dept_code],
                            emp_idx,
                            emp_status,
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

                pref_payload = {
                    "hard_unavailable_slots": hard_unavail,
                    "ranked_slot_preferences": ranked_prefs,
                    "preferred_courses": quals[:2],
                    "comments": comment,
                }
                cur.execute(
                    "SELECT id, encrypted_payload FROM faculty_preferences WHERE term_id = %s AND faculty_id = %s;",
                    (active_term_id, fid),
                )
                existing_pref = cur.fetchone()
                if not existing_pref:
                    pref_id = s.next_id("faculty_preferences")
                    key_id, blob = s.encrypt_row("faculty_preferences", pref_id, pref_payload)
                    cur.execute(
                        """
                        INSERT INTO faculty_preferences (id, term_id, faculty_id, submission_status, encryption_key_id, encrypted_payload)
                        VALUES (%s, %s, %s, 'Submitted', %s, %s);
                        """,
                        (pref_id, active_term_id, fid, key_id, blob),
                    )
                else:
                    # Upgrade legacy uniform seed preferences while preserving any custom user edits
                    pref_id = int(existing_pref["id"])
                    old_pref = cipher.decrypt_json(
                        bytes(existing_pref["encrypted_payload"]),
                        context=EncryptionContext(table="faculty_preferences", column="encrypted_payload", record_id=pref_id),
                    )
                    if old_pref.get("comments") == "Prefer morning blocks; no classes after 17:00.":
                        key_id, blob = s.encrypt_row("faculty_preferences", pref_id, pref_payload)
                        cur.execute(
                            "UPDATE faculty_preferences SET encryption_key_id = %s, encrypted_payload = %s WHERE id = %s;",
                            (key_id, blob, pref_id),
                        )
            counts["faculty"] = len(faculty_ids)

            # 8. Rooms (10 campus rooms across 4 buildings)
            rooms_spec = [
                ("ICT Lab 1", "Computer Laboratory", 40, "ICT Building", ["40 PCs", "Projector"]),
                ("ICT Lab 2", "Computer Laboratory", 35, "ICT Building", ["35 PCs", "Smart board"]),
                ("ICT Lab 3", "Computer Laboratory", 40, "ICT Building", ["40 PCs", "Networking rack", "Projector"]),
                ("ICT 203", "Lecture Room", 45, "ICT Building", ["Projector", "AC"]),
                ("ICT 204", "Lecture Room", 45, "ICT Building", ["Projector", "AC"]),
                ("ACAD 302", "Lecture Room", 50, "Academic Building", ["Projector", "Audio system"]),
                ("ACAD 303", "Lecture Room", 45, "Academic Building", ["Projector", "Whiteboard"]),
                ("CABA 201", "Lecture Room", 45, "Business Building", ["Projector", "AC"]),
                ("CABA 202", "Lecture Room", 40, "Business Building", ["Whiteboard", "AC"]),
                ("Innovation Hub", "Flexible Space", 30, "Research Building", ["Collaboration pods", "Interactive display"]),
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

            # 10. Unscheduled Offerings & Meeting Requirements (pure inputs — no hardcoded times, rooms, or faculty)
            # Tuple: (course_code, section_name, weekly_count, duration_minutes_override)
            # Demonstrates:
            # - 2h course as 1h+1h split (PE 101 BSIT 1A) vs full 2h straight block (PE 101 BSIT 2A)
            # - 3h courses as 1.5h+1.5h splits (2x90m) vs 3h straight blocks (1x180m)
            # - 4h–6h and 7h–8h straight blocks (with prof-specific LEC/LAB overrides)
            course_default_minutes = {
                code: max(60, min(540, round((lec_h + lab_h) * 60)))
                for code, _t, _d, _p, _u, lec_h, lab_h, _rt in courses_spec
            }
            offerings_spec: list[tuple[str, str, int, int | None]] = [
                # BSIT 1A
                ("IT 101", "BSIT 1A", 1, None),
                ("IT 102", "BSIT 1A", 1, None),
                ("GE 104", "BSIT 1A", 2, 90),     # 1.5h + 1.5h split across 2 days
                ("GE 105", "BSIT 1A", 2, 90),     # 1.5h + 1.5h split across 2 days
                ("GE 108", "BSIT 1A", 2, 90),     # 1.5h + 1.5h split across 2 days
                ("PE 101", "BSIT 1A", 2, 60),     # 2h class as 1h + 1h split across 2 days
                # BSIT 2A
                ("IT 211", "BSIT 2A", 1, None),
                ("IT 213", "BSIT 2A", 1, None),
                ("CS 221", "BSIT 2A", 1, None),
                ("GE 105", "BSIT 2A", 2, 90),     # 1.5h + 1.5h split
                ("GE 108", "BSIT 2A", 1, None),   # 3h straight block
                ("PE 101", "BSIT 2A", 1, 120),    # 2h class as one full 2h straight block
                # BSIT 3A
                ("IT 311", "BSIT 3A", 1, None),
                ("IT 312", "BSIT 3A", 1, None),
                ("IT 325", "BSIT 3A", 1, None),
                ("IT 411", "BSIT 3A", 1, None),
                ("GE 104", "BSIT 3A", 2, 90),     # 1.5h + 1.5h split
                # BSIT 4A
                ("IT 312", "BSIT 4A", 1, None),
                ("IT 325", "BSIT 4A", 1, None),
                ("IT 411", "BSIT 4A", 1, None),
                ("IT 412", "BSIT 4A", 1, None),   # 6h–7h straight depending on prof
                ("IT 413", "BSIT 4A", 1, None),   # 8h straight intensive practicum
                # BSCS 2A
                ("CS 211", "BSCS 2A", 1, None),
                ("CS 214", "BSCS 2A", 1, None),
                ("CS 215", "BSCS 2A", 1, None),
                ("CS 221", "BSCS 2A", 1, None),
                ("GE 104", "BSCS 2A", 1, None),   # 3h straight block
                # BSA 2A
                ("ACC 201", "BSA 2A", 1, None),
                ("ACC 202", "BSA 2A", 1, None),
                ("BA 201", "BSA 2A", 1, None),
                ("GE 105", "BSA 2A", 1, None),
                ("GE 108", "BSA 2A", 2, 90),      # 1.5h + 1.5h split
            ]
            expected_total_sessions = sum(wc for _, _, wc, _ in offerings_spec)
            offering_ids: dict[tuple[str, str], tuple[int, int]] = {}
            for course_code, section_name, weekly_count, dur_override in offerings_spec:
                dur_minutes = dur_override or max(30, round(course_default_minutes[course_code] / weekly_count))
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
                    cur.execute(
                        "UPDATE meeting_requirements SET weekly_count = %s, duration_minutes = %s WHERE id = %s;",
                        (weekly_count, dur_minutes, mrid),
                    )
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
                        VALUES (%s, %s, 'Combined', %s, %s, 'Onsite', %s, %s);
                        """,
                        (mrid, oid, weekly_count, dur_minutes, key_id, blob),
                    )
                offering_ids[(course_code, section_name)] = (oid, mrid)
            counts["offerings"] = len(offering_ids)

            # 11. Room Unavailability / Planned Closures (must exist before solver runs)
            room_closures_spec = [
                ("ICT Lab 2", 2, "13:00", "17:00", "Maintenance", "Network infrastructure maintenance and laboratory rewiring."),
                ("ACAD 302", 4, "15:00", "17:00", "InstitutionalEvent", "Weekly College of Arts & Sciences faculty assembly."),
                ("Innovation Hub", 0, "13:00", "15:00", "InstitutionalEvent", "CCIT Research & Extension weekly colloquium."),
            ]
            cur.execute("SELECT COUNT(*) AS cnt FROM room_unavailability WHERE term_id = %s;", (active_term_id,))
            existing_ru_cnt = int(cur.fetchone()["cnt"])
            if existing_ru_cnt < len(room_closures_spec):
                for r_code, d_idx, st_t, en_t, kind, reason in room_closures_spec:
                    cur.execute(
                        "SELECT id FROM room_unavailability WHERE term_id = %s AND room_id = %s;",
                        (active_term_id, room_ids[r_code]),
                    )
                    if cur.fetchone():
                        continue
                    ru_id = s.next_id("room_unavailability")
                    key_id, blob = s.encrypt_row(
                        "room_unavailability",
                        ru_id,
                        {
                            "day_index": d_idx,
                            "start_time": st_t,
                            "end_time": en_t,
                            "date_range": {"start": "2026-08-17", "end": "2026-08-21"},
                            "reason": reason,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO room_unavailability (
                            id, term_id, room_id, reason_kind, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s);
                        """,
                        (ru_id, active_term_id, room_ids[r_code], kind, key_id, blob),
                    )
            counts["room_unavailability"] = len(room_closures_spec)

            # 12. Frozen Schedule Instance + Solver-Generated Initial Baseline (OR-Tools CP-SAT + ALNS)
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
            run_id = int(existing_run["id"]) if existing_run else None

            cur.execute(
                "SELECT id FROM schedule_versions WHERE solver_run_id = %s AND state = 'Draft' LIMIT 1;",
                (run_id,),
            ) if run_id is not None else None
            existing_ver = cur.fetchone() if run_id is not None else None

            cur.execute(
                "SELECT id FROM schedule_versions WHERE term_id = %s AND state = 'Published' LIMIT 1;",
                (active_term_id,),
            )
            pub_ver = cur.fetchone()

            need_solve = existing_run is None or existing_ver is None or pub_ver is None
            if not need_solve and existing_ver is not None:
                cur.execute("SELECT COUNT(*) AS cnt FROM schedule_events WHERE version_id = %s;", (existing_ver["id"],))
                if int(cur.fetchone()["cnt"]) < expected_total_sessions:
                    need_solve = True
            if not need_solve and pub_ver is not None:
                cur.execute("SELECT COUNT(*) AS cnt FROM schedule_events WHERE version_id = %s;", (pub_ver["id"],))
                if int(cur.fetchone()["cnt"]) < expected_total_sessions:
                    need_solve = True

            if need_solve:
                bundle = load_term_instance(
                    cur,
                    cipher,
                    active_term_id,
                    policy_id=policy_id,
                    input_hash=input_hash,
                    policy_hash=policy_hash,
                )
                builder = JointCPSATModelBuilder()
                validator = IndependentScheduleValidator()
                seed_checkpoints: list[tuple[int, float, str, float, float, int, str]] = []

                def _record_seed_checkpoint(
                    iteration: int,
                    elapsed_seconds: float,
                    operator: str,
                    candidate_obj: float,
                    best_obj: float,
                    reward: int,
                    message: str,
                ) -> None:
                    seed_checkpoints.append(
                        (iteration, elapsed_seconds, operator, candidate_obj, best_obj, reward, message)
                    )

                incumbent = builder.solve(
                    bundle.instance,
                    time_limit_seconds=8.0,
                    seed=42,
                    num_workers=4,
                )
                if incumbent.status not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
                    raise RuntimeError(f"Seed solver failed to find feasible schedule: {incumbent.termination_reason}")

                alns = AdaptiveALNSImprover(
                    config=ALNSConfig(max_iterations=8, subproblem_time_limit_seconds=1.5),
                    model_builder=builder,
                    validator=validator,
                )
                outcome = alns.improve(
                    bundle.instance,
                    incumbent,
                    remaining_time_seconds=8.0,
                    seed=42,
                    on_checkpoint=_record_seed_checkpoint,
                )
                val_report = validator.validate_schedule(bundle.instance, outcome.placements)
                if not val_report.is_valid:
                    raise RuntimeError(f"Seed solver output failed validation: {val_report.violations}")

                run_payload = {
                    "termination_reason": outcome.termination_reason,
                    "best_bound": outcome.best_bound,
                    "objective_components": {
                        "unassigned_count": outcome.objective.unassigned_count,
                        "relaxable_violations": outcome.objective.relaxable_violations,
                        "moved_events": outcome.objective.moved_events,
                        "faculty_preference_penalty": outcome.objective.faculty_preference_penalty,
                        "fairness_penalty": outcome.objective.fairness_penalty,
                        "gap_penalty": outcome.objective.gap_penalty,
                        "room_use_penalty": outcome.objective.room_use_penalty,
                        "student_load_penalty": outcome.objective.student_load_penalty,
                        "total_weighted_penalty": outcome.objective.total_soft_penalty,
                        "total_soft_penalty": outcome.objective.total_soft_penalty,
                    },
                    "compute_profile": "OR-Tools CP-SAT + Adaptive ALNS",
                }
                if run_id is None:
                    run_id = s.next_id("solver_runs")
                    r_key, r_blob = s.encrypt_row("solver_runs", run_id, run_payload)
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
                            'joint_cpsat_alns', %s, 42, 300, %s,
                            %s, %s, %s, %s,
                            %s, NOW(), NOW(), %s, %s
                        );
                        """,
                        (
                            run_id,
                            active_term_id,
                            instance_id,
                            policy_id,
                            outcome.status.value,
                            outcome.solver_version,
                            input_hash,
                            policy_hash,
                            val_report.hard_conflict_count,
                            val_report.is_valid,
                            user_ids["admin@prmsu.edu.ph"],
                            r_key,
                            r_blob,
                        ),
                    )
                else:
                    r_key, r_blob = s.encrypt_row("solver_runs", run_id, run_payload)
                    cur.execute(
                        """
                        UPDATE solver_runs
                        SET instance_id = %s, status = %s, solver_version = %s,
                            input_hash = %s, policy_hash = %s,
                            validated_hard_conflicts = %s, is_independently_validated = %s,
                            encryption_key_id = %s, encrypted_payload = %s
                        WHERE id = %s;
                        """,
                        (
                            instance_id,
                            outcome.status.value,
                            outcome.solver_version,
                            input_hash,
                            policy_hash,
                            val_report.hard_conflict_count,
                            val_report.is_valid,
                            r_key,
                            r_blob,
                            run_id,
                        ),
                    )

                # Persist real solver checkpoints in run_metrics
                cur.execute("DELETE FROM run_metrics WHERE solver_run_id = %s;", (run_id,))
                for it, elapsed, op, cand_obj, best_obj, reward, msg in seed_checkpoints:
                    mid = s.next_id("run_metrics")
                    m_key, m_blob = s.encrypt_row(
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
                        (mid, run_id, it, elapsed, m_key, m_blob),
                    )
                counts["run_metrics"] = len(seed_checkpoints)

                def _persist_solver_events(target_version_id: int) -> None:
                    cur.execute("DELETE FROM schedule_events WHERE version_id = %s;", (target_version_id,))
                    meetings_by_id = {m.meeting_id: m for m in bundle.instance.meetings}
                    faculty_by_id = {f.faculty_id: f for f in bundle.instance.faculty}
                    for p in outcome.placements:
                        meta = bundle.meeting_meta.get(p.meeting_id, {})
                        room_info = bundle.room_meta.get(p.room_id, {}) if p.room_id is not None else {}
                        fac_info = bundle.faculty_meta.get(p.faculty_id, {}) if p.faculty_id is not None else {}
                        m_dto = meetings_by_id.get(p.meeting_id)
                        f_dto = faculty_by_id.get(p.faculty_id) if p.faculty_id is not None else None
                        if m_dto is not None:
                            lec_h, lab_h, dur_slots = resolve_meeting_hours_and_slots(
                                m_dto, f_dto, bundle.instance.slot_granularity_minutes
                            )
                        else:
                            lec_h = float(meta.get("default_lecture_hours", 0.0))
                            lab_h = float(meta.get("default_lab_hours", 0.0))
                            dur_slots = int(meta.get("duration_slots", 3))
                        start_t = time_from_slot(p.start_slot) if p.start_slot is not None else None
                        end_t = end_time_from_start(start_t, dur_slots) if start_t else None

                        ev_id = s.next_id("schedule_events")
                        e_key, e_blob = s.encrypt_row(
                            "schedule_events",
                            ev_id,
                            {
                                "course_code": meta.get("course_code", ""),
                                "title": meta.get("title", ""),
                                "section": meta.get("section", ""),
                                "faculty_name": fac_info.get("full_name", "Unassigned"),
                                "room_code": room_info.get("code", "TBA"),
                                "start_time": start_t,
                                "end_time": end_t,
                                "lecture_hours": lec_h,
                                "lab_hours": lab_h,
                                "session_index": int(meta.get("session_index", 1)),
                                "weekly_count": int(meta.get("weekly_count", 1)),
                                "color": meta.get("color", "blue"),
                            },
                        )
                        cur.execute(
                            """
                            INSERT INTO schedule_events (
                                id, version_id, offering_id, meeting_requirement_id,
                                faculty_id, room_id, day_index, start_slot, duration_slots,
                                is_pinned, is_unassigned, encryption_key_id, encrypted_payload
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE, %s, %s, %s);
                            """,
                            (
                                ev_id,
                                target_version_id,
                                meta.get("offering_id"),
                                meta.get("mr_id"),
                                p.faculty_id,
                                p.room_id,
                                p.day_index,
                                p.start_slot,
                                dur_slots,
                                p.is_unassigned,
                                e_key,
                                e_blob,
                            ),
                        )

                if existing_ver:
                    version_id = int(existing_ver["id"])
                else:
                    version_id = s.next_id("schedule_versions")
                    v_key, v_blob = s.encrypt_row(
                        "schedule_versions",
                        version_id,
                        {
                            "label": "AY 2026-2027 1st Sem · Draft v1 (SW-0842)",
                            "notes": outcome.termination_reason,
                            "total_penalty": outcome.objective.total_soft_penalty,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO schedule_versions (
                            id, term_id, solver_run_id, state, revision, is_hard_validated,
                            created_by, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, 'Draft', 1, %s, %s, %s, %s);
                        """,
                        (version_id, active_term_id, run_id, val_report.is_valid, user_ids["admin@prmsu.edu.ph"], v_key, v_blob),
                    )
                _persist_solver_events(version_id)

                if pub_ver:
                    pub_version_id = int(pub_ver["id"])
                else:
                    pub_version_id = s.next_id("schedule_versions")
                    pv_key, pv_blob = s.encrypt_row(
                        "schedule_versions",
                        pub_version_id,
                        {
                            "label": "AY 2026-2027 1st Sem · Published Baseline",
                            "notes": outcome.termination_reason,
                            "total_penalty": outcome.objective.total_soft_penalty,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO schedule_versions (
                            id, term_id, solver_run_id, state, revision, is_hard_validated,
                            created_by, published_at, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, 'Published', 1, %s, %s, NOW(), %s, %s);
                        """,
                        (pub_version_id, active_term_id, run_id, val_report.is_valid, user_ids["admin@prmsu.edu.ph"], pv_key, pv_blob),
                    )
                    cur.execute(
                        "UPDATE terms SET official_version_id = %s WHERE id = %s AND official_version_id IS NULL;",
                        (pub_version_id, active_term_id),
                    )
                _persist_solver_events(pub_version_id)
                counts["schedule_events"] = len(outcome.placements)
            else:
                assert existing_ver is not None and pub_ver is not None and run_id is not None
                version_id = int(existing_ver["id"])
                pub_version_id = int(pub_ver["id"])
                cur.execute("SELECT COUNT(*) AS cnt FROM run_metrics WHERE solver_run_id = %s;", (run_id,))
                counts["run_metrics"] = int(cur.fetchone()["cnt"])
                counts["schedule_events"] = len(offerings_spec)

            # 13. Initial Audit Events (matching dashboardData.ts)
            cur.execute("SELECT COUNT(*) AS cnt FROM audit_events WHERE term_id = %s;", (active_term_id,))
            if cur.fetchone()["cnt"] == 0:
                audit_spec = [
                    ("coordinator@prmsu.edu.ph", "Maria Reyes", "MR", "Review", "SUBMIT_REVIEW", "schedule_version", str(version_id), "Submitted BSIT schedule for department review"),
                    ("admin@prmsu.edu.ph", "Admin Scheduler", "AS", "Policy", "APPROVE_POLICY", "policy", str(policy_id), "Approved policy snapshot POL-2026-1.4"),
                    ("admin@prmsu.edu.ph", "SchedWeave", "SW", "System", "VALIDATE_SCHEDULE", "solver_run", str(run_id), "Completed independent hard-constraint validation on solver-generated baseline"),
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


def reset_and_seed_database() -> dict[str, int]:
    """Truncate seeded domain tables (preserving schema) and re-populate realistic pilot data."""
    apply_migrations()
    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                TRUNCATE TABLE
                    notifications,
                    benchmark_results,
                    experiments,
                    infeasibility_diagnostics,
                    faculty_change_requests,
                    reviews_approvals,
                    repair_changes,
                    disruptions,
                    run_metrics,
                    schedule_events,
                    schedule_versions,
                    solver_runs,
                    schedule_instances,
                    room_unavailability,
                    meeting_requirements,
                    offerings,
                    policy_rules,
                    policies,
                    faculty_preferences,
                    faculty_qualifications,
                    faculty,
                    rooms,
                    sections,
                    courses,
                    programs,
                    academic_days,
                    terms,
                    audit_events
                RESTART IDENTITY CASCADE;
                """
            )
    return seed_database()


if __name__ == "__main__":
    import sys

    if "--reset" in sys.argv:
        summary = reset_and_seed_database()
        print("Reset & re-seeded realistic PRMSU Sta. Cruz pilot data:", summary)
    else:
        summary = seed_database()
        print("Seeded encrypted PRMSU Sta. Cruz pilot data:", summary)
