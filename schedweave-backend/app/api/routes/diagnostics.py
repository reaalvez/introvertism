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
from app.solver.db_loader import load_term_instance
from app.solver.diagnostics import InfeasibilityDiagnosticEngine, RULE_HUMAN_NAMES
from app.solver.dto import SolverStatus
from app.solver.validator import IndependentScheduleValidator

router = APIRouter(prefix="/diagnostics", tags=["Infeasibility Diagnostics"])


def _run_cpsat_diagnostic(cur: Any, cipher: CipherDep, term_id: int) -> dict[str, Any]:
    bundle = load_term_instance(cur, cipher, term_id)

    cur.execute(
        "SELECT id, version_tag FROM policies WHERE term_id = %s ORDER BY CASE WHEN status = 'Approved' THEN 0 ELSE 1 END, id DESC LIMIT 1;",
        (term_id,),
    )
    pol = cur.fetchone()
    policy_tag = str(pol["version_tag"]) if pol else "POL-2026-1.4"

    cur.execute("SELECT id FROM schedule_instances WHERE term_id = %s ORDER BY id DESC LIMIT 1;", (term_id,))
    inst = cur.fetchone()
    snapshot_code = f"SNAP-{term_id}-{int(inst['id']):03d}" if inst else f"SNAP-{term_id}-001"

    engine = InfeasibilityDiagnosticEngine()
    diag = engine.diagnose(bundle.instance, time_limit_seconds=10.0)

    if diag.is_mathematically_proven and diag.solver_status == SolverStatus.INFEASIBLE:
        db_status = "PROVEN_INFEASIBLE"
        headline = f"Mathematically proven infeasibility ({len(diag.conflict_groups)} rule group(s) in assumption core)"
        confidence = "Proven"
    elif diag.solver_status == SolverStatus.UNKNOWN:
        db_status = "UNKNOWN_TIME_LIMIT"
        headline = "Diagnostic budget reached before proof (UNKNOWN)"
        confidence = "Time-limited"
    else:
        db_status = "PRECHECK_FAILED"
        headline = f"Model verified FEASIBLE · {len(diag.conflict_groups)} capacity check(s) monitored"
        confidence = "High"

    return {
        "diagnostic_status": db_status,
        "headline": headline,
        "summary": diag.summary,
        "confidence": confidence,
        "confidence_note": f"OR-Tools CP-SAT assumption analysis on {snapshot_code} and policy {policy_tag}",
        "snapshot_code": snapshot_code,
        "policy_tag": policy_tag,
        "conflict_rule_groups": [
            {
                "rule_key": g.rule_key,
                "human_name": g.human_name,
                "detail": g.detail,
                "affected_count": g.affected_count,
                "evidence_kind": g.evidence_kind,
            }
            for g in diag.conflict_groups
        ],
        "candidate_relaxations": [
            {
                "title": r.title,
                "effect": r.effect,
                "impact": r.impact,
                "requires_approval": r.requires_approval,
            }
            for r in diag.candidate_relaxations
        ],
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
        return _run_cpsat_diagnostic(cur, cipher, term_id)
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
        bundle = load_term_instance(cur, cipher, term_id)
    violations = IndependentScheduleValidator().run_presolve_sanity_checks(bundle.instance)
    return [
        ConflictRuleGroupRead(
            rule_key=v.rule_key,
            human_name=RULE_HUMAN_NAMES.get(v.rule_key, v.rule_key),
            detail=v.message,
            affected_count=1,
            evidence_kind="PRECHECK_BOUND",
        )
        for v in violations
    ]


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


@router.post("/{term_id}/diagnose", summary="Run and persist OR-Tools CP-SAT assumption-core infeasibility diagnosis")
def launch_diagnosis(
    term_id: int,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        diag = _run_cpsat_diagnostic(cur, cipher, term_id)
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
            description=f"Executed OR-Tools CP-SAT assumption-core diagnosis ({diag['diagnostic_status']})",
        )
    return {"id": did, "term_id": term_id, "created_at": created_at, **diag}
