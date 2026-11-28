from datetime import time
from typing import Any

from fastapi import APIRouter

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import ConflictError, NotFoundError
from app.schemas.academic import AcademicDayConfig, TermCreate, TermRead, TermUpdate
from app.services.db_helpers import (
    DAY_NAMES,
    decrypt_row,
    encrypt_row,
    next_id,
    record_audit_event,
    sha256_json,
)

router = APIRouter(prefix="/terms", tags=["Academic Terms"])


def _parse_time_str(val: str, default: time) -> time:
    try:
        parts = [int(p) for p in val.split(":")[:2]]
        return time(parts[0], parts[1])
    except Exception:
        return default


def _load_academic_days(cur: Any, term_id: int, cipher: CipherDep) -> list[AcademicDayConfig]:
    cur.execute(
        """
        SELECT id, day_index, is_teaching_day, encrypted_payload
        FROM academic_days
        WHERE term_id = %s
        ORDER BY day_index ASC;
        """,
        (term_id,),
    )
    rows = cur.fetchall()
    days: list[AcademicDayConfig] = []
    for row in rows:
        did = int(row["id"])
        data = decrypt_row(cipher, "academic_days", did, row["encrypted_payload"])
        windows = data.get("operating_windows") or [{"start": "08:00", "end": "17:00"}]
        first_win = windows[0] if windows else {"start": "08:00", "end": "17:00"}
        days.append(
            AcademicDayConfig(
                day_index=int(row["day_index"]),
                day_name=str(data.get("day_name", DAY_NAMES[int(row["day_index"]) % 7])),
                is_teaching_day=bool(row["is_teaching_day"]),
                start_time=_parse_time_str(str(first_win.get("start", "08:00")), time(8, 0)),
                end_time=_parse_time_str(str(first_win.get("end", "17:00")), time(17, 0)),
                breaks=list(data.get("breaks", [])),
            )
        )
    return days


def _row_to_term_read(row: dict[str, Any], cur: Any, cipher: CipherDep) -> TermRead:
    term_id = int(row["id"])
    data = decrypt_row(cipher, "terms", term_id, row["encrypted_payload"])
    campus = data.get("campus_hours") or {"start": "08:00", "end": "17:00"}
    granularity = int(data.get("slot_granularity_minutes", 30))
    academic_days = _load_academic_days(cur, term_id, cipher)
    teaching_days_count = sum(1 for d in academic_days if d.is_teaching_day) or 5
    slots_per_day = max(1, (8 * 60) // max(15, granularity))
    return TermRead(
        id=term_id,
        code=str(data["code"]),
        label=str(data["label"]),
        semester=str(data["semester"]),
        timezone=str(row["timezone"]),
        start_date=data.get("start_date"),
        end_date=data.get("end_date"),
        slot_granularity_minutes=granularity,
        campus_start=str(campus.get("start", "08:00")),
        campus_end=str(campus.get("end", "17:00")),
        is_active=bool(row["is_active"]),
        is_archived=bool(row["is_archived"]),
        official_version_id=row.get("official_version_id"),
        revision=int(row["revision"]),
        academic_days=academic_days,
        total_teaching_slots=teaching_days_count * slots_per_day,
    )


@router.get("", response_model=list[TermRead], summary="List decrypted academic terms")
def list_terms(_principal: CurrentPrincipalDep, conn: DbDep, cipher: CipherDep) -> list[TermRead]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                t.id, t.timezone, t.is_active, t.is_archived, t.official_version_id,
                t.revision, t.encrypted_payload,
                ad.id AS ad_id, ad.day_index AS ad_day_index,
                ad.is_teaching_day AS ad_is_teaching_day, ad.encrypted_payload AS ad_payload
            FROM terms t
            LEFT JOIN academic_days ad ON ad.term_id = t.id
            ORDER BY t.is_active DESC, t.id ASC, ad.day_index ASC;
            """
        )
        rows = cur.fetchall()

    terms_by_id: dict[int, dict[str, Any]] = {}
    days_by_term: dict[int, list[AcademicDayConfig]] = {}
    for row in rows:
        tid = int(row["id"])
        if tid not in terms_by_id:
            terms_by_id[tid] = row
            days_by_term[tid] = []
        if row.get("ad_id") is not None:
            did = int(row["ad_id"])
            ad_data = decrypt_row(cipher, "academic_days", did, row["ad_payload"])
            windows = ad_data.get("operating_windows") or [{"start": "08:00", "end": "17:00"}]
            first_win = windows[0] if windows else {"start": "08:00", "end": "17:00"}
            day_idx = int(row["ad_day_index"])
            days_by_term[tid].append(
                AcademicDayConfig(
                    day_index=day_idx,
                    day_name=str(ad_data.get("day_name", DAY_NAMES[day_idx % 7])),
                    is_teaching_day=bool(row["ad_is_teaching_day"]),
                    start_time=_parse_time_str(str(first_win.get("start", "08:00")), time(8, 0)),
                    end_time=_parse_time_str(str(first_win.get("end", "17:00")), time(17, 0)),
                    breaks=list(ad_data.get("breaks", [])),
                )
            )

    results: list[TermRead] = []
    for tid, row in terms_by_id.items():
        data = decrypt_row(cipher, "terms", tid, row["encrypted_payload"])
        campus = data.get("campus_hours") or {"start": "08:00", "end": "17:00"}
        granularity = int(data.get("slot_granularity_minutes", 30))
        academic_days = days_by_term[tid]
        teaching_days_count = sum(1 for d in academic_days if d.is_teaching_day) or 5
        slots_per_day = max(1, (8 * 60) // max(15, granularity))
        results.append(
            TermRead(
                id=tid,
                code=str(data["code"]),
                label=str(data["label"]),
                semester=str(data["semester"]),
                timezone=str(row["timezone"]),
                start_date=data.get("start_date"),
                end_date=data.get("end_date"),
                slot_granularity_minutes=granularity,
                campus_start=str(campus.get("start", "08:00")),
                campus_end=str(campus.get("end", "17:00")),
                is_active=bool(row["is_active"]),
                is_archived=bool(row["is_archived"]),
                official_version_id=row.get("official_version_id"),
                revision=int(row["revision"]),
                academic_days=academic_days,
                total_teaching_slots=teaching_days_count * slots_per_day,
            )
        )
    return results


@router.post("", response_model=TermRead, summary="Create academic term and slot grid")
def create_term(
    payload: TermCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> TermRead:
    code_idx = cipher.blind_index(payload.code, purpose="terms.code")
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM terms WHERE code_blind_idx = %s;", (code_idx,))
        if cur.fetchone():
            raise ConflictError(f"Academic term code '{payload.code}' already exists.")

        if payload.is_active:
            cur.execute("UPDATE terms SET is_active = FALSE WHERE is_active = TRUE;")

        tid = next_id(cur, "terms")
        enc_payload = {
            "code": payload.code,
            "label": payload.label,
            "semester": payload.semester,
            "start_date": payload.start_date.isoformat() if payload.start_date else None,
            "end_date": payload.end_date.isoformat() if payload.end_date else None,
            "slot_granularity_minutes": payload.slot_granularity_minutes,
            "campus_hours": {"start": payload.campus_start, "end": payload.campus_end},
            "breaks": [{"label": "Lunch", "start": "12:00", "end": "13:00"}],
        }
        key_id, blob = encrypt_row(cipher, "terms", tid, enc_payload)
        cur.execute(
            """
            INSERT INTO terms (
                id, code_blind_idx, timezone, is_active, is_archived,
                encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, FALSE, %s, %s)
            RETURNING id, timezone, is_active, is_archived, official_version_id, revision, encrypted_payload;
            """,
            (tid, code_idx, payload.timezone, payload.is_active, key_id, blob),
        )
        term_row = cur.fetchone()
        assert term_row is not None

        days_to_insert = payload.academic_days or [
            AcademicDayConfig(day_index=i, day_name=DAY_NAMES[i], is_teaching_day=True)
            for i in range(5)
        ]
        for day in days_to_insert:
            did = next_id(cur, "academic_days")
            d_key_id, d_blob = encrypt_row(
                cipher,
                "academic_days",
                did,
                {
                    "day_name": day.day_name,
                    "operating_windows": [
                        {
                            "start": day.start_time.strftime("%H:%M"),
                            "end": day.end_time.strftime("%H:%M"),
                        }
                    ],
                    "breaks": day.breaks or [{"start": "12:00", "end": "13:00"}],
                },
            )
            cur.execute(
                """
                INSERT INTO academic_days (
                    id, term_id, day_index, is_teaching_day, encryption_key_id, encrypted_payload
                )
                VALUES (%s, %s, %s, %s, %s, %s);
                """,
                (did, tid, day.day_index, day.is_teaching_day, d_key_id, d_blob),
            )

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=tid,
            action="CREATE_TERM",
            resource_type="term",
            resource_id=tid,
            category="Terms",
            description=f"Created academic term {payload.label} ({payload.semester})",
        )
        return _row_to_term_read(term_row, cur, cipher)


@router.put("/{term_id}", response_model=TermRead, summary="Update academic term configuration")
def update_term(
    term_id: int,
    payload: TermUpdate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> TermRead:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, timezone, is_active, is_archived, official_version_id, revision, encrypted_payload
            FROM terms
            WHERE id = %s;
            """,
            (term_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise NotFoundError(f"Academic term {term_id} not found.")

        data = decrypt_row(cipher, "terms", term_id, row["encrypted_payload"])
        if payload.label is not None:
            data["label"] = payload.label
        if payload.semester is not None:
            data["semester"] = payload.semester
        if payload.start_date is not None:
            data["start_date"] = payload.start_date.isoformat()
        if payload.end_date is not None:
            data["end_date"] = payload.end_date.isoformat()
        if payload.slot_granularity_minutes is not None:
            data["slot_granularity_minutes"] = payload.slot_granularity_minutes
        campus = dict(data.get("campus_hours") or {"start": "08:00", "end": "17:00"})
        if payload.campus_start is not None:
            campus["start"] = payload.campus_start
        if payload.campus_end is not None:
            campus["end"] = payload.campus_end
        data["campus_hours"] = campus

        new_timezone = payload.timezone or str(row["timezone"])
        new_active = bool(row["is_active"]) if payload.is_active is None else payload.is_active
        if new_active:
            cur.execute("UPDATE terms SET is_active = FALSE WHERE id <> %s;", (term_id,))

        key_id, blob = encrypt_row(cipher, "terms", term_id, data)
        cur.execute(
            """
            UPDATE terms
            SET timezone = %s,
                is_active = %s,
                revision = revision + 1,
                encryption_key_id = %s,
                encrypted_payload = %s,
                updated_at = NOW()
            WHERE id = %s
            RETURNING id, timezone, is_active, is_archived, official_version_id, revision, encrypted_payload;
            """,
            (new_timezone, new_active, key_id, blob, term_id),
        )
        updated_row = cur.fetchone()
        assert updated_row is not None

        if payload.teaching_day_indices is not None:
            cur.execute("DELETE FROM academic_days WHERE term_id = %s;", (term_id,))
            for day_idx in sorted(set(payload.teaching_day_indices)):
                if 0 <= day_idx <= 6:
                    did = next_id(cur, "academic_days")
                    d_key_id, d_blob = encrypt_row(
                        cipher,
                        "academic_days",
                        did,
                        {
                            "day_name": DAY_NAMES[day_idx],
                            "operating_windows": [campus],
                            "breaks": [{"start": "12:00", "end": "13:00"}],
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO academic_days (
                            id, term_id, day_index, is_teaching_day, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, TRUE, %s, %s);
                        """,
                        (did, term_id, day_idx, d_key_id, d_blob),
                    )

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="UPDATE_TERM",
            resource_type="term",
            resource_id=term_id,
            category="Terms",
            description=f"Updated term configuration for {data.get('label', term_id)}",
        )
        return _row_to_term_read(updated_row, cur, cipher)


@router.get("/{term_id}", response_model=TermRead, summary="Fetch term configuration")
def get_term(term_id: int, _principal: CurrentPrincipalDep, conn: DbDep, cipher: CipherDep) -> TermRead:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, timezone, is_active, is_archived, official_version_id, revision, encrypted_payload
            FROM terms
            WHERE id = %s;
            """,
            (term_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise NotFoundError(f"Academic term {term_id} not found.")
        return _row_to_term_read(row, cur, cipher)


@router.get("/{term_id}/instances", summary="List frozen input snapshots (PRD §13)")
def list_term_instances(
    term_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, term_id, policy_version_id, normalized_input_hash, encrypted_payload, created_at
            FROM schedule_instances
            WHERE term_id = %s
            ORDER BY created_at DESC, id DESC;
            """,
            (term_id,),
        )
        rows = cur.fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        iid = int(row["id"])
        data = decrypt_row(cipher, "schedule_instances", iid, row["encrypted_payload"])
        results.append(
            {
                "id": iid,
                "snapshot_code": f"SNAP-{term_id}-{iid:03d}",
                "term_id": int(row["term_id"]),
                "policy_version_id": int(row["policy_version_id"]),
                "normalized_input_hash": str(row["normalized_input_hash"]),
                "offering_count": int(data.get("offering_count", 0)),
                "policy_tag": str(data.get("policy_tag", "")),
                "created_at": row["created_at"].isoformat(),
            }
        )
    return results


@router.post("/{term_id}/instances", summary="Freeze canonical encrypted InstanceDTO snapshot")
def freeze_term_instance(
    term_id: int,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute("SELECT id, encrypted_payload FROM terms WHERE id = %s;", (term_id,))
        term_row = cur.fetchone()
        if term_row is None:
            raise NotFoundError(f"Academic term {term_id} not found.")
        term_data = decrypt_row(cipher, "terms", term_id, term_row["encrypted_payload"])

        cur.execute(
            """
            SELECT id, version_tag
            FROM policies
            WHERE term_id = %s
            ORDER BY CASE WHEN status = 'Approved' THEN 0 ELSE 1 END, id DESC
            LIMIT 1;
            """,
            (term_id,),
        )
        policy_row = cur.fetchone()
        if policy_row is None:
            raise NotFoundError(f"No scheduling policy found for term {term_id}.")
        policy_id = int(policy_row["id"])
        policy_tag = str(policy_row["version_tag"])

        cur.execute("SELECT id FROM offerings WHERE term_id = %s ORDER BY id;", (term_id,))
        offering_ids = [int(r["id"]) for r in cur.fetchall()]
        cur.execute("SELECT COUNT(*) AS cnt FROM faculty;")
        faculty_cnt = int(cur.fetchone()["cnt"])
        cur.execute("SELECT COUNT(*) AS cnt FROM rooms WHERE is_active = TRUE;")
        rooms_cnt = int(cur.fetchone()["cnt"])

        input_hash = sha256_json(
            {
                "term_id": term_id,
                "policy_id": policy_id,
                "offering_ids": offering_ids,
                "faculty_cnt": faculty_cnt,
                "rooms_cnt": rooms_cnt,
            }
        )

        cur.execute(
            """
            SELECT id, created_at
            FROM schedule_instances
            WHERE term_id = %s AND policy_version_id = %s AND normalized_input_hash = %s;
            """,
            (term_id, policy_id, input_hash),
        )
        existing = cur.fetchone()
        if existing:
            iid = int(existing["id"])
            created_at = existing["created_at"].isoformat()
        else:
            iid = next_id(cur, "schedule_instances")
            key_id, blob = encrypt_row(
                cipher,
                "schedule_instances",
                iid,
                {
                    "term_code": term_data.get("code", f"TERM-{term_id}"),
                    "offering_count": len(offering_ids),
                    "faculty_count": faculty_cnt,
                    "rooms_count": rooms_cnt,
                    "policy_tag": policy_tag,
                },
            )
            cur.execute(
                """
                INSERT INTO schedule_instances (
                    id, term_id, policy_version_id, normalized_input_hash,
                    created_by, encryption_key_id, encrypted_payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING created_at;
                """,
                (iid, term_id, policy_id, input_hash, principal.user_id, key_id, blob),
            )
            created_at = cur.fetchone()["created_at"].isoformat()
            record_audit_event(
                cur,
                cipher,
                principal,
                term_id=term_id,
                action="FREEZE_INSTANCE",
                resource_type="schedule_instance",
                resource_id=iid,
                category="Solver",
                description=f"Froze canonical input snapshot SNAP-{term_id}-{iid:03d} ({len(offering_ids)} offerings)",
            )

    return {
        "id": iid,
        "snapshot_code": f"SNAP-{term_id}-{iid:03d}",
        "term_id": term_id,
        "policy_version_id": policy_id,
        "normalized_input_hash": input_hash,
        "offering_count": len(offering_ids),
        "policy_tag": policy_tag,
        "created_at": created_at,
    }
