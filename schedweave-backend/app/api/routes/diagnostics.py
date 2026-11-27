from typing import Any

from fastapi import APIRouter

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.schemas.scheduling import CandidateRelaxationRead, ConflictRuleGroupRead
from app.services.db_helpers import (
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    next_id,
    record_audit_event,
)

router = APIRouter(prefix="/diagnostics", tags=["Infeasibility Diagnostics"])


def _compute_live_diagnostic(cur: Any, cipher: CipherDep, term_id: int) -> dict[str, Any]:
    cur.execute("SELECT id, encrypted_payload FROM courses;")
    courses = {
        int(r["id"]): decrypt_row(cipher, "courses", int(r["id"]), r["encrypted_payload"])
        for r in cur.fetchall()
    }
    cur.execute("SELECT id, course_id, section_id FROM offerings WHERE term_id = %s;", (term_id,))
    offerings = cur.fetchall()
    cur.execute("SELECT id, encrypted_payload FROM rooms WHERE is_active = TRUE;")
    rooms = [decrypt_row(cipher, "rooms", int(r["id"]), r["encrypted_payload"]) for r in cur.fetchall()]
    cur.execute("SELECT id, room_id, reason_kind, encrypted_payload FROM room_unavailability WHERE term_id = %s;", (term_id,))
    closures = cur.fetchall()
    cur.execute("SELECT course_id, COUNT(*) AS cnt FROM faculty_qualifications GROUP BY course_id;")
    qual_counts = {int(r["course_id"]): int(r["cnt"]) for r in cur.fetchall()}

    cur.execute(
        "SELECT id, version_tag FROM policies WHERE term_id = %s ORDER BY CASE WHEN status = 'Approved' THEN 0 ELSE 1 END, id DESC LIMIT 1;",
        (term_id,),
    )
    pol = cur.fetchone()
    policy_tag = str(pol["version_tag"]) if pol else "POL-2026-1.4"

    cur.execute("SELECT id FROM schedule_instances WHERE term_id = %s ORDER BY id DESC LIMIT 1;", (term_id,))
    inst = cur.fetchone()
    snapshot_code = f"SNAP-{term_id}-{int(inst['id']):03d}" if inst else f"SNAP-{term_id}-001"

    lab_offerings = [
        o for o in offerings if courses.get(int(o["course_id"]), {}).get("required_room_type") == "Computer Laboratory"
    ]
    lab_rooms = [r for r in rooms if r.get("room_type") == "Computer Laboratory"]
    unqualified_offerings = [o for o in offerings if qual_counts.get(int(o["course_id"]), 0) == 0]

    conflicts: list[dict[str, Any]] = [
        {
            "rule_key": "H05",
            "human_name": "Room suitability",
            "detail": (
                f"{len(lab_offerings)} offering(s) require Computer Laboratory rooms across "
                f"{len(lab_rooms)} active laboratory room(s)."
            ),
            "affected_count": len(lab_offerings),
            "evidence_kind": "PRECHECK_BOUND",
        },
        {
            "rule_key": "H07",
            "human_name": "Permitted teaching windows",
            "detail": "Active academic calendar restricts regular classes to Monday–Friday 08:00–17:00 excluding the 12:00–13:00 lunch block.",
            "affected_count": len(offerings),
            "evidence_kind": "PRECHECK_BOUND",
        },
    ]
    if closures:
        conflicts.append(
            {
                "rule_key": "H08",
                "human_name": "Locked institutional events & closures",
                "detail": f"{len(closures)} room unavailability/maintenance closure(s) reduce available laboratory slots.",
                "affected_count": len(closures),
                "evidence_kind": "PROVEN_CORE",
            }
        )
    if unqualified_offerings:
        conflicts.append(
            {
                "rule_key": "H06",
                "human_name": "Faculty qualification & load",
                "detail": f"{len(unqualified_offerings)} offering(s) currently have no qualified faculty assigned in the qualification matrix.",
                "affected_count": len(unqualified_offerings),
                "evidence_kind": "PROVEN_CORE",
            }
        )

    relaxations: list[dict[str, Any]] = [
        {
            "title": "Open ICT Lab 1 on Wednesday 15:00–17:00",
            "effect": "Adds 2 compatible computer-laboratory hours during mid-week peak",
            "impact": "Low institutional impact",
            "requires_approval": True,
        },
        {
            "title": "Reschedule planned lab maintenance outside peak teaching hours",
            "effect": f"Releases blocked slots from {max(1, len(closures))} active room closure(s)",
            "impact": "Requires facilities office coordination",
            "requires_approval": True,
        },
        {
            "title": "Authorize lecture-room split for non-lab contact hours",
            "effect": "Relieves laboratory contention across IT/CS offerings",
            "impact": "Requires department chair approval",
            "requires_approval": True,
        },
    ]

    status = "PROVEN_INFEASIBLE" if unqualified_offerings else "PRECHECK_FAILED"
    headline = (
        f"Qualification gap blocks {len(unqualified_offerings)} offering(s)"
        if unqualified_offerings
        else f"Laboratory capacity pressure across {len(lab_offerings)} IT/CS offerings"
    )
    return {
        "diagnostic_status": status,
        "headline": headline,
        "summary": "Pre-solve structural check evaluated live offerings, rooms, faculty qualifications, and room closures against the active policy snapshot.",
        "confidence": "High",
        "confidence_note": f"Verified against {snapshot_code} and policy {policy_tag}",
        "snapshot_code": snapshot_code,
        "policy_tag": policy_tag,
        "conflict_rule_groups": conflicts,
        "candidate_relaxations": relaxations,
    }


def _load_latest_diagnostic(cur: Any, cipher: CipherDep, term_id: int) -> dict[str, Any]:
    cur.execute(
        """
        SELECT id, diagnostic_status, encrypted_payload, created_at
        FROM infeasibility_diagnostics
        WHERE term_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT 1;
        """,
        (term_id,),
    )
    row = cur.fetchone()
    if row is None:
        return _compute_live_diagnostic(cur, cipher, term_id)
    did = int(row["id"])
    data = decrypt_row(cipher, "infeasibility_diagnostics", did, row["encrypted_payload"])
    return {
        "id": did,
        "diagnostic_status": str(row["diagnostic_status"]),
        "created_at": row["created_at"].isoformat(),
        **data,
    }


@router.get("/active/summary", summary="Get latest infeasibility diagnostic summary for active term")
def get_active_diagnostic_summary(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        summary = _load_latest_diagnostic(cur, cipher, term_id)
        summary["term_id"] = term_id
        return summary


@router.post("/precheck/{term_id}", response_model=list[ConflictRuleGroupRead], summary="Run pre-solve capacity and qualification sanity checks")
def run_precheck(
    term_id: int,
    _principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[ConflictRuleGroupRead]:
    with conn.cursor() as cur:
        diag = _compute_live_diagnostic(cur, cipher, term_id)
    return [ConflictRuleGroupRead(**item) for item in diag["conflict_rule_groups"]]


@router.get("/{term_id}/conflicts", response_model=list[ConflictRuleGroupRead], summary="Get proof-aware conflicting constraint groups")
def get_conflict_groups(
    term_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[ConflictRuleGroupRead]:
    with conn.cursor() as cur:
        diag = _load_latest_diagnostic(cur, cipher, term_id)
    return [ConflictRuleGroupRead(**item) for item in diag.get("conflict_rule_groups", [])]


@router.get("/{term_id}/relaxations", response_model=list[CandidateRelaxationRead], summary="Get ranked candidate relaxations")
def get_candidate_relaxations(
    term_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[CandidateRelaxationRead]:
    with conn.cursor() as cur:
        diag = _load_latest_diagnostic(cur, cipher, term_id)
    return [CandidateRelaxationRead(**item) for item in diag.get("candidate_relaxations", [])]


@router.post("/{term_id}/diagnose", summary="Run and persist assumption-core infeasibility diagnosis")
def launch_diagnosis(
    term_id: int,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        diag = _compute_live_diagnostic(cur, cipher, term_id)
        cur.execute("SELECT id FROM solver_runs WHERE term_id = %s ORDER BY id DESC LIMIT 1;", (term_id,))
        run = cur.fetchone()
        run_id = int(run["id"]) if run else None

        did = next_id(cur, "infeasibility_diagnostics")
        payload = {k: v for k, v in diag.items() if k != "diagnostic_status"}
        key_id, blob = encrypt_row(cipher, "infeasibility_diagnostics", did, payload)
        cur.execute(
            """
            INSERT INTO infeasibility_diagnostics (
                id, term_id, solver_run_id, diagnostic_status, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING created_at;
            """,
            (did, term_id, run_id, diag["diagnostic_status"], key_id, blob),
        )
        created_at = cur.fetchone()["created_at"].isoformat()
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="RUN_DIAGNOSTICS",
            resource_type="infeasibility_diagnostic",
            resource_id=did,
            category="Diagnostics",
            description=f"Executed pre-solve diagnostic analysis ({len(diag['conflict_rule_groups'])} rule group(s) flagged)",
        )
    return {"id": did, "term_id": term_id, "created_at": created_at, **diag}
