from typing import Any

from fastapi import APIRouter

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import ConflictError, NotFoundError
from app.schemas.academic import (
    CourseCreate,
    CourseRead,
    CourseUpdate,
    DepartmentRead,
    MeetingRequirementCreate,
    OfferingCreate,
    OfferingRead,
    OfferingUpdate,
    ProgramCreate,
    ProgramRead,
    SectionCreate,
    SectionRead,
)
from app.services.db_helpers import (
    REQUEST_TERM_ID,
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    next_id,
    record_audit_event,
)

router = APIRouter(prefix="/catalog", tags=["Academic Catalog"])


@router.get("/departments", response_model=list[DepartmentRead], summary="List academic departments")
def list_departments(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[DepartmentRead]:
    with conn.cursor() as cur:
        cur.execute("SELECT id, encrypted_payload FROM departments ORDER BY id ASC;")
        rows = cur.fetchall()
    return [
        DepartmentRead(
            id=int(r["id"]),
            code=str(d["code"]),
            name=str(d["name"]),
            college=str(d.get("college", d["name"])),
        )
        for r in rows
        for d in [decrypt_row(cipher, "departments", int(r["id"]), r["encrypted_payload"])]
    ]


@router.get("/programs", response_model=list[ProgramRead], summary="List academic programs")
def list_programs(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[ProgramRead]:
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
            sec_counts AS (
                SELECT s.program_id, COUNT(*) AS cnt
                FROM sections s
                JOIN active_term t ON t.id = s.term_id
                GROUP BY s.program_id
            ),
            off_counts AS (
                SELECT s.program_id, COUNT(*) AS cnt
                FROM offerings o
                JOIN sections s ON s.id = o.section_id
                JOIN active_term t ON t.id = o.term_id
                GROUP BY s.program_id
            )
            SELECT
                p.id, p.department_id, p.readiness_status, p.encrypted_payload,
                d.encrypted_payload AS dept_payload,
                COALESCE(sc.cnt, 0) AS sections_cnt,
                COALESCE(oc.cnt, 0) AS offerings_cnt
            FROM programs p
            LEFT JOIN departments d ON d.id = p.department_id
            LEFT JOIN sec_counts sc ON sc.program_id = p.id
            LEFT JOIN off_counts oc ON oc.program_id = p.id
            ORDER BY p.id ASC;
            """,
            (requested_term_id,),
        )
        rows = cur.fetchall()

    dept_cache: dict[int, dict[str, Any]] = {}
    results: list[ProgramRead] = []
    for row in rows:
        pid = int(row["id"])
        data = decrypt_row(cipher, "programs", pid, row["encrypted_payload"])
        did = int(row["department_id"])
        dept = dept_cache.get(did)
        if dept is None:
            dept = (
                decrypt_row(cipher, "departments", did, row["dept_payload"])
                if row.get("dept_payload") is not None
                else {}
            )
            dept_cache[did] = dept
        results.append(
            ProgramRead(
                id=pid,
                department_id=did,
                code=str(data["code"]),
                name=str(data["name"]),
                degree_level=str(data.get("degree_level", "Undergraduate")),
                readiness_status=row["readiness_status"],
                department_name=str(dept.get("college") or dept.get("name", "")),
                department_code=str(dept.get("code", "")),
                offerings_count=int(row["offerings_cnt"]),
                sections_count=int(row["sections_cnt"]),
            )
        )
    return results


@router.post("/programs", response_model=ProgramRead, summary="Create academic program")
def create_program(
    payload: ProgramCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> ProgramRead:
    code_idx = cipher.blind_index(payload.code, purpose="programs.code")
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM programs WHERE code_blind_idx = %s;", (code_idx,))
        if cur.fetchone():
            raise ConflictError(f"Program code '{payload.code}' already exists.")

        pid = next_id(cur, "programs")
        key_id, blob = encrypt_row(
            cipher,
            "programs",
            pid,
            {"code": payload.code, "name": payload.name, "degree_level": payload.degree_level},
        )
        cur.execute(
            """
            INSERT INTO programs (id, department_id, code_blind_idx, readiness_status, encryption_key_id, encrypted_payload)
            VALUES (%s, %s, %s, 'Ready', %s, %s);
            """,
            (pid, payload.department_id, code_idx, key_id, blob),
        )
        cur.execute("SELECT encrypted_payload FROM departments WHERE id = %s;", (payload.department_id,))
        dept_row = cur.fetchone()
        dept_data = (
            decrypt_row(cipher, "departments", payload.department_id, dept_row["encrypted_payload"])
            if dept_row
            else {}
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=get_active_term_id(cur),
            action="CREATE_PROGRAM",
            resource_type="program",
            resource_id=pid,
            category="Catalog",
            description=f"Added program {payload.code} — {payload.name}",
        )
    return ProgramRead(
        id=pid,
        department_id=payload.department_id,
        code=payload.code,
        name=payload.name,
        degree_level=payload.degree_level,
        readiness_status="Ready",
        department_name=str(dept_data.get("college") or dept_data.get("name", "")),
        department_code=str(dept_data.get("code", "")),
        offerings_count=0,
        sections_count=0,
    )


@router.get("/courses", response_model=list[CourseRead], summary="List courses")
def list_courses(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[CourseRead]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.department_id, c.program_id, c.encrypted_payload,
                   p.encrypted_payload AS prog_payload,
                   d.encrypted_payload AS dept_payload
            FROM courses c
            LEFT JOIN programs p ON p.id = c.program_id
            LEFT JOIN departments d ON d.id = c.department_id
            ORDER BY c.id ASC;
            """
        )
        rows = cur.fetchall()

    prog_cache: dict[int, dict[str, Any]] = {}
    dept_cache: dict[int, dict[str, Any]] = {}
    results: list[CourseRead] = []
    for row in rows:
        cid = int(row["id"])
        data = decrypt_row(cipher, "courses", cid, row["encrypted_payload"])

        prog = None
        if row.get("program_id") is not None and row.get("prog_payload") is not None:
            pid = int(row["program_id"])
            prog = prog_cache.get(pid)
            if prog is None:
                prog = decrypt_row(cipher, "programs", pid, row["prog_payload"])
                prog_cache[pid] = prog

        dept = None
        if row.get("department_id") is not None and row.get("dept_payload") is not None:
            did = int(row["department_id"])
            dept = dept_cache.get(did)
            if dept is None:
                dept = decrypt_row(cipher, "departments", did, row["dept_payload"])
                dept_cache[did] = dept

        results.append(
            CourseRead(
                id=cid,
                department_id=row.get("department_id"),
                program_id=row.get("program_id"),
                code=str(data["code"]),
                title=str(data["title"]),
                units=float(data.get("units", 3.0)),
                lecture_hours=float(data.get("lecture_hours", 3.0)),
                lab_hours=float(data.get("lab_hours", 0.0)),
                required_room_type=str(data.get("required_room_type", "Lecture Room")),
                program_code=str(prog["code"]) if prog else "All Programs",
                department_code=str(dept["code"]) if dept else "",
            )
        )
    return results


@router.post("/courses", response_model=CourseRead, summary="Create course")
def create_course(
    payload: CourseCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> CourseRead:
    code_idx = cipher.blind_index(payload.code, purpose="courses.code")
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM courses WHERE code_blind_idx = %s;", (code_idx,))
        if cur.fetchone():
            raise ConflictError(f"Course code '{payload.code}' already exists.")

        cid = next_id(cur, "courses")
        key_id, blob = encrypt_row(
            cipher,
            "courses",
            cid,
            {
                "code": payload.code,
                "title": payload.title,
                "units": payload.units,
                "lecture_hours": payload.lecture_hours,
                "lab_hours": payload.lab_hours,
                "required_room_type": payload.required_room_type,
            },
        )
        cur.execute(
            """
            INSERT INTO courses (id, department_id, program_id, code_blind_idx, encryption_key_id, encrypted_payload)
            VALUES (%s, %s, %s, %s, %s, %s);
            """,
            (cid, payload.department_id, payload.program_id, code_idx, key_id, blob),
        )
        prog_code = "All Programs"
        if payload.program_id is not None:
            cur.execute("SELECT encrypted_payload FROM programs WHERE id = %s;", (payload.program_id,))
            pr = cur.fetchone()
            if pr:
                prog_code = str(decrypt_row(cipher, "programs", payload.program_id, pr["encrypted_payload"])["code"])

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=get_active_term_id(cur),
            action="CREATE_COURSE",
            resource_type="course",
            resource_id=cid,
            category="Catalog",
            description=f"Added course {payload.code} — {payload.title}",
        )
    return CourseRead(
        id=cid,
        **payload.model_dump(),
        program_code=prog_code,
    )


@router.patch("/courses/{course_id}", response_model=CourseRead, summary="Update course default LEC/LAB hours and room requirement")
def update_course(
    course_id: int,
    payload: CourseUpdate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> CourseRead:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, department_id, program_id, encrypted_payload FROM courses WHERE id = %s;",
            (course_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise NotFoundError(f"Course {course_id} not found.")
        data = decrypt_row(cipher, "courses", course_id, row["encrypted_payload"])
        if payload.title is not None:
            data["title"] = payload.title
        if payload.units is not None:
            data["units"] = payload.units
        if payload.lecture_hours is not None:
            data["lecture_hours"] = payload.lecture_hours
        if payload.lab_hours is not None:
            data["lab_hours"] = payload.lab_hours
        if payload.required_room_type is not None:
            data["required_room_type"] = payload.required_room_type

        key_id, blob = encrypt_row(cipher, "courses", course_id, data)
        cur.execute(
            "UPDATE courses SET encryption_key_id = %s, encrypted_payload = %s, updated_at = NOW() WHERE id = %s;",
            (key_id, blob, course_id),
        )

        # Keep active-term Combined meeting requirements in sync with updated course LEC+LAB hours
        # while preserving each offering's weekly split count (e.g. 2x1h or 2x1.5h vs 1x full block).
        total_hours = float(data.get("lecture_hours", 0.0)) + float(data.get("lab_hours", 0.0))
        if total_hours > 0 and (payload.lecture_hours is not None or payload.lab_hours is not None):
            total_minutes = max(30, min(540, round(total_hours * 60)))
            cur.execute(
                """
                UPDATE meeting_requirements mr
                SET duration_minutes = GREATEST(30, LEAST(540, ROUND(%s::numeric / GREATEST(mr.weekly_count, 1))))
                FROM offerings o
                WHERE mr.offering_id = o.id AND o.course_id = %s AND mr.meeting_kind = 'Combined';
                """,
                (total_minutes, course_id),
            )

        prog_code = "All Programs"
        if row.get("program_id") is not None:
            cur.execute("SELECT encrypted_payload FROM programs WHERE id = %s;", (row["program_id"],))
            pr = cur.fetchone()
            if pr:
                prog_code = str(decrypt_row(cipher, "programs", int(row["program_id"]), pr["encrypted_payload"])["code"])
        dept_code = ""
        if row.get("department_id") is not None:
            cur.execute("SELECT encrypted_payload FROM departments WHERE id = %s;", (row["department_id"],))
            dr = cur.fetchone()
            if dr:
                dept_code = str(decrypt_row(cipher, "departments", int(row["department_id"]), dr["encrypted_payload"])["code"])

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=get_active_term_id(cur),
            action="UPDATE_COURSE",
            resource_type="course",
            resource_id=course_id,
            category="Catalog",
            description=f"Updated {data.get('code')} contact hours ({data.get('lecture_hours')}L / {data.get('lab_hours')}Lab)",
        )
    return CourseRead(
        id=course_id,
        department_id=row.get("department_id"),
        program_id=row.get("program_id"),
        code=str(data["code"]),
        title=str(data["title"]),
        units=float(data.get("units", 3.0)),
        lecture_hours=float(data.get("lecture_hours", 3.0)),
        lab_hours=float(data.get("lab_hours", 0.0)),
        required_room_type=str(data.get("required_room_type", "Lecture Room")),
        program_code=prog_code,
        department_code=dept_code,
    )


@router.get("/sections", response_model=list[SectionRead], summary="List sections / cohorts")
def list_sections(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    term_id: int | None = None,
) -> list[SectionRead]:
    requested_term_id = term_id if term_id is not None else REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        if term_id is not None:
            cur.execute(
                """
                WITH off_counts AS (
                    SELECT section_id, COUNT(*) AS cnt
                    FROM offerings
                    WHERE term_id = %s
                    GROUP BY section_id
                )
                SELECT s.id, s.term_id, s.program_id, s.year_level, s.encrypted_payload,
                       p.encrypted_payload AS prog_payload,
                       COALESCE(oc.cnt, 0) AS offerings_cnt
                FROM sections s
                LEFT JOIN programs p ON p.id = s.program_id
                LEFT JOIN off_counts oc ON oc.section_id = s.id
                WHERE s.term_id = %s
                ORDER BY s.id ASC;
                """,
                (term_id, term_id),
            )
        else:
            cur.execute(
                """
                WITH active_term AS (
                    SELECT id
                    FROM terms
                    ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                    LIMIT 1
                ),
                off_counts AS (
                    SELECT o.section_id, COUNT(*) AS cnt
                    FROM offerings o
                    JOIN active_term t ON t.id = o.term_id
                    GROUP BY o.section_id
                )
                SELECT s.id, s.term_id, s.program_id, s.year_level, s.encrypted_payload,
                       p.encrypted_payload AS prog_payload,
                       COALESCE(oc.cnt, 0) AS offerings_cnt
                FROM sections s
                JOIN active_term t ON t.id = s.term_id
                LEFT JOIN programs p ON p.id = s.program_id
                LEFT JOIN off_counts oc ON oc.section_id = s.id
                ORDER BY s.id ASC;
                """,
                (requested_term_id,),
            )
        rows = cur.fetchall()

    prog_cache: dict[int, dict[str, Any]] = {}
    results: list[SectionRead] = []
    for row in rows:
        sid = int(row["id"])
        data = decrypt_row(cipher, "sections", sid, row["encrypted_payload"])
        pid = int(row["program_id"])
        prog = prog_cache.get(pid)
        if prog is None:
            prog = (
                decrypt_row(cipher, "programs", pid, row["prog_payload"])
                if row.get("prog_payload") is not None
                else {}
            )
            prog_cache[pid] = prog
        off_cnt = int(row["offerings_cnt"])
        results.append(
            SectionRead(
                id=sid,
                term_id=int(row["term_id"]),
                program_id=pid,
                name=str(data["name"]),
                year_level=int(row["year_level"]),
                expected_size=int(data.get("expected_size", 35)),
                cohort_tags=list(data.get("cohort_tags", [])),
                program_code=str(prog.get("code", "")),
                offerings_count=off_cnt,
                status_label="Complete" if off_cnt > 0 else "No offerings",
            )
        )
    return results


@router.post("/sections", response_model=SectionRead, summary="Create section / cohort")
def create_section(
    payload: SectionCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> SectionRead:
    name_idx = cipher.blind_index(payload.name, purpose="sections.name")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM sections WHERE term_id = %s AND name_blind_idx = %s;",
            (payload.term_id, name_idx),
        )
        if cur.fetchone():
            raise ConflictError(f"Section '{payload.name}' already exists for this term.")

        sid = next_id(cur, "sections")
        key_id, blob = encrypt_row(
            cipher,
            "sections",
            sid,
            {
                "name": payload.name,
                "expected_size": payload.expected_size,
                "cohort_tags": payload.cohort_tags,
                "permitted_window": {"start": "08:00", "end": "17:00"},
            },
        )
        cur.execute(
            """
            INSERT INTO sections (id, term_id, program_id, name_blind_idx, year_level, encryption_key_id, encrypted_payload)
            VALUES (%s, %s, %s, %s, %s, %s, %s);
            """,
            (sid, payload.term_id, payload.program_id, name_idx, payload.year_level, key_id, blob),
        )
        cur.execute("SELECT encrypted_payload FROM programs WHERE id = %s;", (payload.program_id,))
        pr = cur.fetchone()
        prog_code = (
            str(decrypt_row(cipher, "programs", payload.program_id, pr["encrypted_payload"])["code"])
            if pr
            else ""
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=payload.term_id,
            action="CREATE_SECTION",
            resource_type="section",
            resource_id=sid,
            category="Catalog",
            description=f"Added section {payload.name} ({prog_code}, Year {payload.year_level})",
        )
    return SectionRead(
        id=sid,
        **payload.model_dump(),
        program_code=prog_code,
        offerings_count=0,
        status_label="No offerings",
    )


@router.get("/offerings", response_model=list[OfferingRead], summary="List course offerings and meeting requirements")
def list_offerings(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    term_id: int | None = None,
) -> list[OfferingRead]:
    requested_term_id = term_id if term_id is not None else REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        if term_id is not None:
            cur.execute(
                """
                SELECT
                    o.id, o.term_id, o.course_id, o.section_id, o.merged_group_key,
                    o.modality, o.is_mandatory, o.encrypted_payload,
                    mr.id AS mr_id, mr.meeting_kind, mr.weekly_count, mr.duration_minutes,
                    mr.modality AS mr_modality, mr.encrypted_payload AS mr_payload
                FROM offerings o
                LEFT JOIN meeting_requirements mr ON mr.offering_id = o.id
                WHERE o.term_id = %s
                ORDER BY o.id ASC, mr.id ASC;
                """,
                (term_id,),
            )
        else:
            cur.execute(
                """
                WITH active_term AS (
                    SELECT id
                    FROM terms
                    ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                    LIMIT 1
                )
                SELECT
                    o.id, o.term_id, o.course_id, o.section_id, o.merged_group_key,
                    o.modality, o.is_mandatory, o.encrypted_payload,
                    mr.id AS mr_id, mr.meeting_kind, mr.weekly_count, mr.duration_minutes,
                    mr.modality AS mr_modality, mr.encrypted_payload AS mr_payload
                FROM offerings o
                JOIN active_term t ON t.id = o.term_id
                LEFT JOIN meeting_requirements mr ON mr.offering_id = o.id
                ORDER BY o.id ASC, mr.id ASC;
                """,
                (requested_term_id,),
            )
        rows = cur.fetchall()

    offerings_by_id: dict[int, dict[str, Any]] = {}
    meetings_by_offering: dict[int, list[MeetingRequirementCreate]] = {}
    for row in rows:
        oid = int(row["id"])
        if oid not in offerings_by_id:
            offerings_by_id[oid] = row
            meetings_by_offering[oid] = []
        if row.get("mr_id") is not None:
            m_data = decrypt_row(cipher, "meeting_requirements", int(row["mr_id"]), row["mr_payload"])
            meetings_by_offering[oid].append(
                MeetingRequirementCreate(
                    meeting_kind=row["meeting_kind"],
                    weekly_count=int(row["weekly_count"]),
                    duration_minutes=int(row["duration_minutes"]),
                    modality=row["mr_modality"],
                    required_room_type=m_data.get("required_room_type"),
                    same_faculty_required=bool(m_data.get("same_faculty_required", True)),
                )
            )

    results: list[OfferingRead] = []
    for oid, row in offerings_by_id.items():
        data = decrypt_row(cipher, "offerings", oid, row["encrypted_payload"])
        results.append(
            OfferingRead(
                id=oid,
                term_id=int(row["term_id"]),
                course_id=int(row["course_id"]),
                section_id=int(row["section_id"]),
                merged_group_key=row.get("merged_group_key"),
                modality=row["modality"],
                is_mandatory=bool(row["is_mandatory"]),
                meetings=meetings_by_offering[oid],
                course_code=str(data.get("course_code", "")),
                section_name=str(data.get("section_name", "")),
            )
        )
    return results


@router.post("/offerings", response_model=OfferingRead, summary="Create course offering with meeting requirements")
def create_offering(
    payload: OfferingCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> OfferingRead:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM offerings WHERE term_id = %s AND course_id = %s AND section_id = %s;",
            (payload.term_id, payload.course_id, payload.section_id),
        )
        if cur.fetchone():
            raise ConflictError("This course offering already exists for the selected section and term.")

        cur.execute("SELECT encrypted_payload FROM courses WHERE id = %s;", (payload.course_id,))
        c_row = cur.fetchone()
        c_code = str(decrypt_row(cipher, "courses", payload.course_id, c_row["encrypted_payload"])["code"]) if c_row else ""
        cur.execute("SELECT encrypted_payload FROM sections WHERE id = %s;", (payload.section_id,))
        s_row = cur.fetchone()
        s_name = str(decrypt_row(cipher, "sections", payload.section_id, s_row["encrypted_payload"])["name"]) if s_row else ""

        oid = next_id(cur, "offerings")
        key_id, blob = encrypt_row(
            cipher,
            "offerings",
            oid,
            {"course_code": c_code, "section_name": s_name, "enrollment_cap": 40},
        )
        cur.execute(
            """
            INSERT INTO offerings (
                id, term_id, course_id, section_id, merged_group_key, modality,
                is_mandatory, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                oid,
                payload.term_id,
                payload.course_id,
                payload.section_id,
                payload.merged_group_key,
                payload.modality,
                payload.is_mandatory,
                key_id,
                blob,
            ),
        )
        meetings = payload.meetings or [MeetingRequirementCreate(meeting_kind="Combined", weekly_count=1, duration_minutes=90)]
        for m in meetings:
            mrid = next_id(cur, "meeting_requirements")
            m_key, m_blob = encrypt_row(
                cipher,
                "meeting_requirements",
                mrid,
                {
                    "required_room_type": m.required_room_type,
                    "same_faculty_required": m.same_faculty_required,
                },
            )
            cur.execute(
                """
                INSERT INTO meeting_requirements (
                    id, offering_id, meeting_kind, weekly_count, duration_minutes,
                    modality, encryption_key_id, encrypted_payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (mrid, oid, m.meeting_kind, m.weekly_count, m.duration_minutes, m.modality, m_key, m_blob),
            )

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=payload.term_id,
            action="CREATE_OFFERING",
            resource_type="offering",
            resource_id=oid,
            category="Catalog",
            description=f"Added offering {c_code} for section {s_name}",
        )
    return OfferingRead(id=oid, **payload.model_dump(), course_code=c_code, section_name=s_name)


@router.patch("/offerings/{offering_id}", response_model=OfferingRead, summary="Update offering split/block session requirements")
def update_offering(
    offering_id: int,
    payload: OfferingUpdate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> OfferingRead:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, term_id, course_id, section_id, merged_group_key, modality, is_mandatory, encrypted_payload
            FROM offerings
            WHERE id = %s;
            """,
            (offering_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise NotFoundError(f"Offering {offering_id} not found.")
        data = decrypt_row(cipher, "offerings", offering_id, row["encrypted_payload"])
        new_modality = payload.modality or row["modality"]
        new_mandatory = payload.is_mandatory if payload.is_mandatory is not None else bool(row["is_mandatory"])

        cur.execute(
            "UPDATE offerings SET modality = %s, is_mandatory = %s WHERE id = %s;",
            (new_modality, new_mandatory, offering_id),
        )

        if payload.meetings is not None and len(payload.meetings) > 0:
            cur.execute("DELETE FROM meeting_requirements WHERE offering_id = %s;", (offering_id,))
            for m in payload.meetings:
                mrid = next_id(cur, "meeting_requirements")
                m_key, m_blob = encrypt_row(
                    cipher,
                    "meeting_requirements",
                    mrid,
                    {
                        "required_room_type": m.required_room_type,
                        "same_faculty_required": m.same_faculty_required,
                    },
                )
                cur.execute(
                    """
                    INSERT INTO meeting_requirements (
                        id, offering_id, meeting_kind, weekly_count, duration_minutes,
                        modality, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (mrid, offering_id, m.meeting_kind, m.weekly_count, m.duration_minutes, m.modality, m_key, m_blob),
                )

        cur.execute(
            """
            SELECT id, meeting_kind, weekly_count, duration_minutes, modality, encrypted_payload
            FROM meeting_requirements
            WHERE offering_id = %s
            ORDER BY id ASC;
            """,
            (offering_id,),
        )
        meetings: list[MeetingRequirementCreate] = []
        for m in cur.fetchall():
            m_data = decrypt_row(cipher, "meeting_requirements", int(m["id"]), m["encrypted_payload"])
            meetings.append(
                MeetingRequirementCreate(
                    meeting_kind=m["meeting_kind"],
                    weekly_count=int(m["weekly_count"]),
                    duration_minutes=int(m["duration_minutes"]),
                    modality=m["modality"],
                    required_room_type=m_data.get("required_room_type"),
                    same_faculty_required=bool(m_data.get("same_faculty_required", True)),
                )
            )

        summary_str = ", ".join(f"{m.weekly_count}x{m.duration_minutes}m" for m in meetings)
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=int(row["term_id"]),
            action="UPDATE_OFFERING",
            resource_type="offering",
            resource_id=offering_id,
            category="Catalog",
            description=f"Updated {data.get('course_code')} ({data.get('section_name')}) session format to {summary_str}",
        )
    return OfferingRead(
        id=offering_id,
        term_id=int(row["term_id"]),
        course_id=int(row["course_id"]),
        section_id=int(row["section_id"]),
        merged_group_key=row.get("merged_group_key"),
        modality=new_modality,
        is_mandatory=new_mandatory,
        meetings=meetings,
        course_code=str(data.get("course_code", "")),
        section_name=str(data.get("section_name", "")),
    )
