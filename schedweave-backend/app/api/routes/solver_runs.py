from typing import Any

from fastapi import APIRouter

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import ObjectiveBreakdown, SolverRunCreate, SolverRunRead
from app.services.db_helpers import (
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    next_id,
    record_audit_event,
    sha256_json,
)

router = APIRouter(prefix="/solver-runs", tags=["Solver Runs & Generation"])


def _row_to_solver_run_read(row: dict[str, Any], cipher: CipherDep) -> SolverRunRead:
    rid = int(row["id"])
    data = decrypt_row(cipher, "solver_runs", rid, row["encrypted_payload"])
    obj_raw = data.get("objective_components")
    objective = None
    if isinstance(obj_raw, dict):
        objective = ObjectiveBreakdown(
            unassigned_count=int(obj_raw.get("unassigned_count", 0)),
            relaxable_violations=int(obj_raw.get("relaxable_violations", 0)),
            moved_events=int(obj_raw.get("moved_events", 0)),
            faculty_preference_penalty=float(obj_raw.get("faculty_preference_penalty", 0.0)),
            fairness_penalty=float(obj_raw.get("fairness_penalty", 0.0)),
            gap_penalty=float(obj_raw.get("gap_penalty", 0.0)),
            room_use_penalty=float(obj_raw.get("room_use_penalty", 0.0)),
            student_load_penalty=float(obj_raw.get("student_load_penalty", 0.0)),
            total_weighted_penalty=float(
                obj_raw.get("total_weighted_penalty", obj_raw.get("total_soft_penalty", 0.0))
            ),
        )
    return SolverRunRead(
        id=rid,
        run_code=str(row["run_code"]),
        term_id=int(row["term_id"]),
        instance_id=int(row["instance_id"]),
        algorithm=row["algorithm"],
        status=row["status"],
        seed=int(row["seed"]),
        allocated_time_seconds=int(row["allocated_time_seconds"]),
        solver_version=str(row["solver_version"]),
        input_hash=str(row["input_hash"]),
        policy_hash=str(row["policy_hash"]),
        validated_hard_conflicts=row.get("validated_hard_conflicts"),
        is_independently_validated=bool(row["is_independently_validated"]),
        objective=objective,
        created_at=row["created_at"],
    )


@router.get("", response_model=list[SolverRunRead], summary="List solver runs")
def list_solver_runs(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    term_id: int | None = None,
) -> list[SolverRunRead]:
    with conn.cursor() as cur:
        resolved_term_id = term_id or get_active_term_id(cur)
        cur.execute(
            """
            SELECT id, run_code, term_id, instance_id, algorithm, status, seed,
                   allocated_time_seconds, solver_version, input_hash, policy_hash,
                   validated_hard_conflicts, is_independently_validated, encrypted_payload, created_at
            FROM solver_runs
            WHERE term_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 30;
            """,
            (resolved_term_id,),
        )
        rows = cur.fetchall()
    return [_row_to_solver_run_read(row, cipher) for row in rows]


@router.post("", response_model=SolverRunRead, summary="Enqueue durable solver run for async worker execution (PRD §11, §13)")
def create_solver_run(
    payload: SolverRunCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> SolverRunRead:
    with conn.cursor() as cur:
        term_id = payload.term_id or get_active_term_id(cur)

        if payload.idempotency_key:
            cur.execute(
                """
                SELECT id, run_code, term_id, instance_id, algorithm, status, seed,
                       allocated_time_seconds, solver_version, input_hash, policy_hash,
                       validated_hard_conflicts, is_independently_validated, encrypted_payload, created_at
                FROM solver_runs
                WHERE idempotency_key = %s;
                """,
                (payload.idempotency_key,),
            )
            existing = cur.fetchone()
            if existing is not None:
                return _row_to_solver_run_read(existing, cipher)

        cur.execute(
            """
            SELECT id, policy_version_id, normalized_input_hash
            FROM schedule_instances
            WHERE id = %s AND term_id = %s;
            """,
            (payload.instance_id, term_id),
        )
        inst = cur.fetchone()
        if inst is None:
            cur.execute(
                """
                SELECT id, policy_version_id, normalized_input_hash
                FROM schedule_instances
                WHERE term_id = %s
                ORDER BY id DESC
                LIMIT 1;
                """,
                (term_id,),
            )
            inst = cur.fetchone()
        if inst is None:
            raise NotFoundError(f"No frozen input snapshot found for term {term_id}.")

        instance_id = int(inst["id"])
        policy_id = int(inst["policy_version_id"])
        input_hash = str(inst["normalized_input_hash"])

        cur.execute("SELECT policy_hash FROM policies WHERE id = %s;", (policy_id,))
        p_row = cur.fetchone()
        policy_hash = str(p_row["policy_hash"]) if p_row else sha256_json({"policy_id": policy_id})

        run_id = next_id(cur, "solver_runs")
        run_code = f"SW-{842 + run_id:04d}"
        run_payload = {
            "termination_reason": "Queued for durable PostgreSQL worker execution",
            "compute_profile": "8 vCPU · 16 GB",
            "config": payload.config,
        }
        r_key, r_blob = encrypt_row(cipher, "solver_runs", run_id, run_payload)
        cur.execute(
            """
            INSERT INTO solver_runs (
                id, run_code, idempotency_key, term_id, instance_id, policy_version_id,
                baseline_version_id, algorithm, status, seed, allocated_time_seconds,
                solver_version, input_hash, policy_hash, validated_hard_conflicts,
                is_independently_validated, created_by, encryption_key_id, encrypted_payload
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, 'QUEUED', %s, %s,
                'joint-v0.8.2', %s, %s, NULL,
                FALSE, %s, %s, %s
            )
            RETURNING id, run_code, term_id, instance_id, algorithm, status, seed,
                      allocated_time_seconds, solver_version, input_hash, policy_hash,
                      validated_hard_conflicts, is_independently_validated, encrypted_payload, created_at;
            """,
            (
                run_id,
                run_code,
                payload.idempotency_key,
                term_id,
                instance_id,
                policy_id,
                payload.baseline_version_id,
                payload.algorithm,
                payload.seed,
                payload.allocated_time_seconds,
                input_hash,
                policy_hash,
                principal.user_id,
                r_key,
                r_blob,
            ),
        )
        run_row = cur.fetchone()
        assert run_row is not None

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="QUEUE_SOLVER_RUN",
            resource_type="solver_run",
            resource_id=run_id,
            category="Solver",
            description=f"Queued {payload.algorithm} solver run {run_code} (seed {payload.seed})",
        )
        return _row_to_solver_run_read(run_row, cipher)


@router.get("/{run_id}", response_model=SolverRunRead, summary="Get solver status, bounds, and metrics (PRD §13)")
def get_solver_run(
    run_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> SolverRunRead:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, run_code, term_id, instance_id, algorithm, status, seed,
                   allocated_time_seconds, solver_version, input_hash, policy_hash,
                   validated_hard_conflicts, is_independently_validated, encrypted_payload, created_at
            FROM solver_runs
            WHERE id = %s;
            """,
            (run_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise NotFoundError(f"Solver run {run_id} not found.")
    return _row_to_solver_run_read(row, cipher)


@router.post("/{run_id}/cancel", response_model=MessageResponse, summary="Cancel active solver run safely (PRD §13)")
def cancel_solver_run(
    run_id: int,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute("SELECT id, term_id, run_code, status FROM solver_runs WHERE id = %s;", (run_id,))
        row = cur.fetchone()
        if row is None:
            raise NotFoundError(f"Solver run {run_id} not found.")
        cur.execute(
            """
            UPDATE solver_runs
            SET cancel_requested = TRUE,
                status = CASE WHEN status = 'QUEUED' THEN 'CANCELLED' ELSE status END,
                completed_at = CASE WHEN status = 'QUEUED' THEN NOW() ELSE completed_at END
            WHERE id = %s;
            """,
            (run_id,),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=int(row["term_id"]),
            action="CANCEL_SOLVER_RUN",
            resource_type="solver_run",
            resource_id=run_id,
            category="Solver",
            description=f"Requested safe cancellation for solver run {row['run_code']}",
        )
    return MessageResponse(message=f"Cancellation requested for run {row['run_code']}.", scaffold=False)


@router.get("/{run_id}/metrics", summary="Get solver objective trace and ALNS operator logs")
def get_solver_run_metrics(
    run_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM solver_runs WHERE id = %s;", (run_id,))
        if cur.fetchone() is None:
            raise NotFoundError(f"Solver run {run_id} not found.")
        cur.execute(
            """
            SELECT id, iteration, elapsed_seconds, encrypted_payload, recorded_at
            FROM run_metrics
            WHERE solver_run_id = %s
            ORDER BY iteration ASC, id ASC;
            """,
            (run_id,),
        )
        rows = cur.fetchall()

    trace: list[dict[str, Any]] = []
    for row in rows:
        mid = int(row["id"])
        data = decrypt_row(cipher, "run_metrics", mid, row["encrypted_payload"])
        trace.append(
            {
                "id": mid,
                "iteration": int(row["iteration"]),
                "elapsed_seconds": float(row["elapsed_seconds"]),
                "operator": str(data.get("operator", "alns")),
                "candidate_obj": float(data.get("candidate_obj", 0.0)),
                "best_obj": float(data.get("best_obj", 0.0)),
                "reward": int(data.get("reward", 0)),
                "message": str(data.get("message", "")),
                "recorded_at": row["recorded_at"].isoformat(),
            }
        )
    return trace
