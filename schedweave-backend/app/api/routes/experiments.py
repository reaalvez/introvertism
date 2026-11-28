from statistics import median
from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep, ResearcherOrAdminDep
from app.core.exceptions import NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import ExperimentCreate
from app.services.db_helpers import (
    REQUEST_TERM_ID,
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    next_id,
    record_audit_event,
)

router = APIRouter(prefix="/experiments", tags=["Benchmark Lab & Experiments"])

ALGORITHM_DISPLAY: dict[str, tuple[str, str]] = {
    "joint_cpsat_alns": ("Joint CP-SAT + adaptive ALNS", "Proposed condition D"),
    "joint_cpsat": ("Joint CP-SAT only", "Required baseline"),
    "joint_cpsat_fixed_lns": ("Joint CP-SAT + fixed LNS", "Ablation baseline"),
    "phased_cpsat": ("Phased CP-SAT baseline", "Required baseline"),
    "plain_ga": ("Plain genetic algorithm", "Required baseline"),
    "minimal_change_repair": ("Minimal-change repair", "Repair benchmark"),
    "infeasibility_diagnostic": ("Diagnostic assumption core", "Diagnostic benchmark"),
}


def _aggregate_rows(rows: list[dict[str, Any]], cipher: CipherDep) -> tuple[list[dict[str, Any]], int]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        bid = int(row["id"])
        data = decrypt_row(cipher, "benchmark_results", bid, row["encrypted_payload"])
        grouped.setdefault(str(row["algorithm"]), []).append(
            {
                "seed": int(row["paired_seed"]),
                "is_feasible": bool(row["is_feasible"]),
                "hard_conflicts": int(row["hard_conflicts"]),
                "role_label": str(data.get("role_label", ALGORITHM_DISPLAY.get(str(row["algorithm"]), ("", "Baseline"))[1])),
                "total_penalty": float(data.get("total_penalty", 0.0)),
                "runtime_seconds": float(data.get("runtime_seconds", 0.0)),
                "peak_ram_mb": int(data.get("peak_ram_mb", 0)),
            }
        )

    methods: list[dict[str, Any]] = []
    for alg, items in grouped.items():
        display_name, default_role = ALGORITHM_DISPLAY.get(alg, (alg, "Baseline"))
        feas_rate = round((sum(1 for i in items if i["is_feasible"]) / max(len(items), 1)) * 100.0, 1)
        med_pen = round(median([i["total_penalty"] for i in items]), 1)
        med_rt = round(median([i["runtime_seconds"] for i in items]), 1)
        med_conf = int(round(median([i["hard_conflicts"] for i in items])))
        mins = int(med_rt // 60)
        secs = int(med_rt % 60)
        methods.append(
            {
                "algorithm": alg,
                "name": display_name,
                "role": items[0].get("role_label", default_role),
                "runs": len(items),
                "feasibility_rate": f"{feas_rate:.1f}%",
                "median_penalty": f"{med_pen:,.0f}",
                "median_runtime": f"{mins:02d}:{secs:02d}",
                "hard_conflicts": str(med_conf),
            }
        )
    return methods, len(rows)


def _aggregate_experiment_results(cur: Any, cipher: CipherDep, experiment_id: int) -> tuple[list[dict[str, Any]], int]:
    cur.execute(
        """
        SELECT id, algorithm, paired_seed, is_feasible, hard_conflicts, encrypted_payload
        FROM benchmark_results
        WHERE experiment_id = %s
        ORDER BY id ASC;
        """,
        (experiment_id,),
    )
    return _aggregate_rows(cur.fetchall(), cipher)


@router.get("", summary="List benchmark experiments and reproducibility records")
def list_experiments(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[dict[str, Any]]:
    requested_term_id = REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            )
            SELECT e.id, e.term_id, e.instance_id, e.code_commit_sha, e.status,
                   e.encrypted_payload, e.created_at, e.completed_at,
                   si.normalized_input_hash, p.policy_hash
            FROM experiments e
            JOIN active_term t ON t.id = e.term_id
            JOIN schedule_instances si ON si.id = e.instance_id
            JOIN policies p ON p.id = si.policy_version_id
            ORDER BY e.created_at DESC, e.id DESC;
            """,
            (requested_term_id,),
        )
        rows = cur.fetchall()
        results_by_exp: dict[int, list[dict[str, Any]]] = {}
        if rows:
            exp_ids = [int(r["id"]) for r in rows]
            cur.execute(
                """
                SELECT id, experiment_id, algorithm, paired_seed, is_feasible, hard_conflicts, encrypted_payload
                FROM benchmark_results
                WHERE experiment_id = ANY(%s)
                ORDER BY id ASC;
                """,
                (exp_ids,),
            )
            for br in cur.fetchall():
                results_by_exp.setdefault(int(br["experiment_id"]), []).append(br)

    results: list[dict[str, Any]] = []
    for row in rows:
        eid = int(row["id"])
        term_id = int(row["term_id"])
        data = decrypt_row(cipher, "experiments", eid, row["encrypted_payload"])
        methods, completed_runs = _aggregate_rows(results_by_exp.get(eid, []), cipher)
        ih = str(row["normalized_input_hash"])
        ph = str(row["policy_hash"])
        algorithms = list(data.get("algorithms", []))
        seeds = list(data.get("seeds", []))
        results.append(
            {
                "id": eid,
                "code": str(data.get("code", f"EXP-{eid:03d}")),
                "name": str(data.get("name", f"Experiment #{eid}")),
                "experiment_code": str(data.get("experiment_code", "E1")),
                "dataset_label": str(data.get("dataset_label", "Active Term Pilot")),
                "snapshot_code": str(data.get("snapshot_code", f"SNAP-{term_id}-{int(row['instance_id']):03d}")),
                "policy_tag": str(data.get("policy_tag", "POL-2026-1.4")),
                "status": str(row["status"]),
                "algorithms": algorithms,
                "seeds": seeds,
                "completed_runs": completed_runs,
                "total_planned_runs": len(algorithms) * len(seeds),
                "time_limit_seconds": int(data.get("time_limit_seconds", 300)),
                "reproducibility": [
                    {"label": "Input hash", "value": f"{ih[:6]}…{ih[-4:]}"},
                    {"label": "Policy hash", "value": f"{ph[:6]}…{ph[-4:]}"},
                    {"label": "Model version", "value": str(data.get("solver_version", "joint-v0.8.2"))},
                    {"label": "Compute profile", "value": str(data.get("compute_profile", "8 vCPU · 16 GB"))},
                    {"label": "Code commit", "value": str(row["code_commit_sha"])},
                ],
                "methods": methods,
                "created_at": row["created_at"].isoformat(),
            }
        )
    return results


@router.post("", summary="Enqueue paired-seed benchmark experiment for durable worker execution (PRD §13)")
def create_experiment(
    payload: ExperimentCreate,
    principal: ResearcherOrAdminDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_id = payload.term_id or get_active_term_id(cur)
        cur.execute(
            "SELECT id, policy_version_id, normalized_input_hash FROM schedule_instances WHERE term_id = %s ORDER BY id DESC LIMIT 1;",
            (term_id,),
        )
        inst = cur.fetchone()
        if inst is None:
            raise NotFoundError(f"No frozen input snapshot found for term {term_id}.")
        instance_id = int(inst["id"])
        policy_id = int(inst["policy_version_id"])
        cur.execute("SELECT version_tag FROM policies WHERE id = %s;", (policy_id,))
        pol = cur.fetchone()
        policy_tag = str(pol["version_tag"]) if pol else "POL-2026-1.4"

        eid = next_id(cur, "experiments")
        exp_code_label = f"EXP-{26 + eid:03d}"
        seeds_capped = list(payload.seeds)[:10]
        e_key, e_blob = encrypt_row(
            cipher,
            "experiments",
            eid,
            {
                "code": exp_code_label,
                "name": payload.name,
                "experiment_code": payload.experiment_code,
                "dataset_label": f"Term #{term_id} Pilot Dataset",
                "snapshot_code": f"SNAP-{term_id}-{instance_id:03d}",
                "policy_tag": policy_tag,
                "algorithms": list(payload.algorithms),
                "seeds": seeds_capped,
                "time_limit_seconds": payload.time_limit_seconds,
                "compute_profile": "8 vCPU · 16 GB",
                "solver_version": "joint-v0.8.2",
            },
        )
        cur.execute(
            """
            INSERT INTO experiments (
                id, term_id, instance_id, code_commit_sha, status,
                created_by, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, '5075a85', 'Queued', %s, %s, %s);
            """,
            (eid, term_id, instance_id, principal.user_id, e_key, e_blob),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="QUEUE_EXPERIMENT",
            resource_type="experiment",
            resource_id=eid,
            category="Benchmarks",
            description=f"Queued benchmark experiment {exp_code_label} ({len(payload.algorithms)} methods × {len(seeds_capped)} seeds)",
        )

    return {
        "id": eid,
        "code": exp_code_label,
        "name": payload.name,
        "status": "Queued",
        "methods": [],
    }


@router.post("/{experiment_id}/cancel", response_model=MessageResponse, summary="Cancel queued or running benchmark experiment")
def cancel_experiment(
    experiment_id: int,
    principal: ResearcherOrAdminDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute("SELECT id, term_id, status FROM experiments WHERE id = %s;", (experiment_id,))
        row = cur.fetchone()
        if row is None:
            raise NotFoundError(f"Experiment {experiment_id} not found.")
        cur.execute(
            "UPDATE experiments SET status = 'Failed', completed_at = NOW() WHERE id = %s AND status IN ('Queued', 'Running');",
            (experiment_id,),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=int(row["term_id"]),
            action="CANCEL_EXPERIMENT",
            resource_type="experiment",
            resource_id=experiment_id,
            category="Benchmarks",
            description=f"Cancelled benchmark experiment #{experiment_id}",
        )
    return MessageResponse(message=f"Cancelled experiment #{experiment_id}.", scaffold=False)


@router.get("/{experiment_id}/results", summary="Get de-identified benchmark metrics across conditions")
def get_experiment_results(
    experiment_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute("SELECT id, status FROM experiments WHERE id = %s;", (experiment_id,))
        exp = cur.fetchone()
        if exp is None:
            raise NotFoundError(f"Experiment {experiment_id} not found.")
        methods, completed_runs = _aggregate_experiment_results(cur, cipher, experiment_id)
    return {
        "experiment_id": experiment_id,
        "status": str(exp["status"]),
        "completed_runs": completed_runs,
        "methods": methods,
    }
