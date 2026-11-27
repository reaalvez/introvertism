"""Durable PostgreSQL-backed OR-Tools solver & benchmark worker loop (PRD §11).

Run in a dedicated bounded process:
    python -m app.worker.runner

Responsibilities:
- Claim `QUEUED` (or lease-expired `RUNNING`) jobs from `solver_runs` using
  `FOR UPDATE SKIP LOCKED`.
- Decrypt frozen term data via `load_term_instance` into an immutable `InstanceDTO`.
- Execute real OR-Tools Joint CP-SAT, Adaptive ALNS, Fixed LNS, Phased CP-SAT, or Plain GA.
- Renew lease heartbeats and honor `cancel_requested` safely between checkpoints.
- Validate every candidate schedule via `IndependentScheduleValidator` (H01-H10).
- Persist encrypted `schedule_versions`, `schedule_events`, `run_metrics`, and
  paired-seed `benchmark_results` without ever mutating published schedules.
"""

from __future__ import annotations

import logging
import socket
import time

from app.core.config import get_settings
from app.core.crypto import AES256GCMCipher, get_cipher
from app.core.logging import configure_logging
from app.db.connection import db_session
from app.services.db_helpers import (
    decrypt_row,
    encrypt_row,
    end_time_from_start,
    next_id,
    record_audit_event,
    time_from_slot,
)
from app.solver.alns import ALNSConfig, AdaptiveALNSImprover
from app.solver.baselines.phased_cpsat import PhasedCPSATBaseline
from app.solver.baselines.plain_ga import PlainGeneticAlgorithmBaseline
from app.solver.db_loader import load_term_instance, load_version_placements
from app.solver.dto import InstanceDTO, PlacementDTO, SolveOutcome, SolverStatus, resolve_meeting_hours_and_slots
from app.solver.model_builder import JointCPSATModelBuilder
from app.solver.validator import IndependentScheduleValidator

logger = logging.getLogger("schedweave.worker")

ALGORITHM_DISPLAY: dict[str, tuple[str, str]] = {
    "joint_cpsat_alns": ("Joint CP-SAT + adaptive ALNS", "Proposed condition D"),
    "joint_cpsat": ("Joint CP-SAT only", "Required baseline"),
    "joint_cpsat_fixed_lns": ("Joint CP-SAT + fixed LNS", "Ablation baseline"),
    "phased_cpsat": ("Phased CP-SAT baseline", "Required baseline"),
    "plain_ga": ("Plain genetic algorithm", "Required baseline"),
}


def _dispatch_algorithm(
    algorithm: str,
    instance: InstanceDTO,
    *,
    time_limit_seconds: float,
    seed: int,
    hints: tuple[PlacementDTO, ...] | None = None,
    allow_partial: bool = False,
    on_checkpoint=None,  # type: ignore[no-untyped-def]
    should_cancel=None,  # type: ignore[no-untyped-def]
) -> SolveOutcome:
    builder = JointCPSATModelBuilder()
    validator = IndependentScheduleValidator()

    if algorithm == "joint_cpsat":
        outcome = builder.solve(
            instance,
            time_limit_seconds=time_limit_seconds,
            seed=seed,
            hints=hints,
            allow_partial=allow_partial,
        )
        if on_checkpoint:
            on_checkpoint(
                1,
                outcome.elapsed_seconds,
                "joint_cpsat",
                outcome.objective.total_soft_penalty,
                outcome.objective.total_soft_penalty,
                5 if outcome.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) else 0,
                outcome.termination_reason,
            )
        return outcome

    if algorithm == "joint_cpsat_fixed_lns":
        cp_budget = max(1.5, min(time_limit_seconds * 0.4, 8.0))
        incumbent = builder.solve(
            instance,
            time_limit_seconds=cp_budget,
            seed=seed,
            hints=hints,
            allow_partial=allow_partial,
        )
        if on_checkpoint:
            on_checkpoint(
                0,
                incumbent.elapsed_seconds,
                "joint_cpsat_init",
                incumbent.objective.total_soft_penalty,
                incumbent.objective.total_soft_penalty,
                5 if incumbent.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) else 0,
                incumbent.termination_reason,
            )
        if incumbent.status not in (SolverStatus.FEASIBLE, SolverStatus.OPTIMAL):
            return incumbent
        alns = AdaptiveALNSImprover(
            config=ALNSConfig(decay_alpha=1.0, max_iterations=8, subproblem_time_limit_seconds=1.5),
            model_builder=builder,
            validator=validator,
        )
        return alns.improve(
            instance,
            incumbent,
            remaining_time_seconds=max(2.0, min(time_limit_seconds - cp_budget, 12.0)),
            seed=seed,
            on_checkpoint=on_checkpoint,
            should_cancel=should_cancel,
        )

    if algorithm == "phased_cpsat":
        outcome = PhasedCPSATBaseline().solve(
            instance,
            time_limit_seconds=min(time_limit_seconds, 12.0),
            seed=seed,
        )
        if on_checkpoint:
            on_checkpoint(
                1,
                outcome.elapsed_seconds,
                "phased_cpsat",
                outcome.objective.total_soft_penalty,
                outcome.objective.total_soft_penalty,
                3 if outcome.status == SolverStatus.FEASIBLE else 0,
                outcome.termination_reason,
            )
        return outcome

    if algorithm == "plain_ga":
        outcome = PlainGeneticAlgorithmBaseline(population_size=28, max_generations=60).solve(
            instance,
            time_limit_seconds=min(time_limit_seconds, 8.0),
            seed=seed,
        )
        if on_checkpoint:
            on_checkpoint(
                1,
                outcome.elapsed_seconds,
                "plain_ga",
                outcome.objective.total_soft_penalty,
                outcome.objective.total_soft_penalty,
                3 if outcome.status == SolverStatus.FEASIBLE else 0,
                outcome.termination_reason,
            )
        return outcome

    # Default: Proposed Condition D — Joint CP-SAT + Adaptive ALNS
    cp_budget = max(1.5, min(time_limit_seconds * 0.35, 8.0))
    incumbent = builder.solve(
        instance,
        time_limit_seconds=cp_budget,
        seed=seed,
        hints=hints,
        allow_partial=allow_partial,
    )
    if on_checkpoint:
        on_checkpoint(
            0,
            incumbent.elapsed_seconds,
            "joint_cpsat_init",
            incumbent.objective.total_soft_penalty,
            incumbent.objective.total_soft_penalty,
            5 if incumbent.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) else 0,
            incumbent.termination_reason,
        )
    if incumbent.status not in (SolverStatus.FEASIBLE, SolverStatus.OPTIMAL):
        return incumbent

    alns = AdaptiveALNSImprover(
        config=ALNSConfig(max_iterations=10, subproblem_time_limit_seconds=1.5),
        model_builder=builder,
        validator=validator,
    )
    return alns.improve(
        instance,
        incumbent,
        remaining_time_seconds=max(2.0, min(time_limit_seconds - cp_budget, 15.0)),
        seed=seed,
        on_checkpoint=on_checkpoint,
        should_cancel=should_cancel,
    )


def _claim_next_solver_run(worker_id: str, lease_seconds: int) -> int | None:
    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id
                FROM solver_runs
                WHERE (status = 'QUEUED' AND cancel_requested = FALSE)
                   OR (status = 'RUNNING' AND lease_expires_at IS NOT NULL AND lease_expires_at < NOW() AND cancel_requested = FALSE)
                ORDER BY created_at ASC, id ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1;
                """
            )
            row = cur.fetchone()
            if row is None:
                return None
            run_id = int(row["id"])
            cur.execute(
                """
                UPDATE solver_runs
                SET status = 'RUNNING',
                    lease_owner = %s,
                    lease_expires_at = NOW() + make_interval(secs => %s),
                    started_at = COALESCE(started_at, NOW())
                WHERE id = %s;
                """,
                (worker_id, lease_seconds, run_id),
            )
            return run_id


def _execute_solver_run(
    run_id: int,
    *,
    worker_id: str,
    lease_seconds: int,
    cipher: AES256GCMCipher,
    step_delay_seconds: float = 0.0,
) -> str:
    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, run_code, term_id, instance_id, policy_version_id, baseline_version_id,
                       algorithm, seed, allocated_time_seconds, input_hash, policy_hash,
                       created_by, encrypted_payload
                FROM solver_runs
                WHERE id = %s;
                """,
                (run_id,),
            )
            run_row = cur.fetchone()
            if run_row is None:
                return "MISSING"

            term_id = int(run_row["term_id"])
            policy_id = int(run_row["policy_version_id"])
            run_code = str(run_row["run_code"])
            algorithm = str(run_row["algorithm"])
            seed = int(run_row["seed"])
            allocated_seconds = int(run_row["allocated_time_seconds"])
            baseline_version_id = run_row.get("baseline_version_id")
            created_by = run_row.get("created_by")
            run_payload = decrypt_row(cipher, "solver_runs", run_id, run_row["encrypted_payload"])
            cfg = run_payload.get("config") or {}
            allow_partial = bool(cfg.get("allow_partial", False))

            bundle = load_term_instance(
                cur,
                cipher,
                term_id,
                policy_id=policy_id,
                input_hash=str(run_row["input_hash"]),
                policy_hash=str(run_row["policy_hash"]),
            )
            hints = (
                load_version_placements(cur, int(baseline_version_id))
                if baseline_version_id is not None and cfg.get("warm_start", True)
                else None
            )

    cancelled_flag = False

    def check_cancel() -> bool:
        nonlocal cancelled_flag
        with db_session() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT cancel_requested FROM solver_runs WHERE id = %s;", (run_id,))
                row = cur.fetchone()
                cancelled_flag = row is None or bool(row["cancel_requested"])
                return cancelled_flag

    def on_checkpoint(
        iteration: int,
        elapsed_seconds: float,
        operator: str,
        candidate_obj: float,
        best_obj: float,
        reward: int,
        message: str,
    ) -> None:
        with db_session() as conn:
            with conn.cursor() as cur:
                mid = next_id(cur, "run_metrics")
                m_key, m_blob = encrypt_row(
                    cipher,
                    "run_metrics",
                    mid,
                    {
                        "operator": operator,
                        "candidate_obj": candidate_obj,
                        "best_obj": best_obj,
                        "reward": reward,
                        "message": message,
                    },
                )
                cur.execute(
                    """
                    INSERT INTO run_metrics (
                        id, solver_run_id, iteration, elapsed_seconds, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, %s, %s, %s);
                    """,
                    (mid, run_id, iteration, elapsed_seconds, m_key, m_blob),
                )
                cur.execute(
                    "UPDATE solver_runs SET lease_expires_at = NOW() + make_interval(secs => %s) WHERE id = %s;",
                    (lease_seconds, run_id),
                )
        if step_delay_seconds > 0:
            time.sleep(step_delay_seconds)

    # Execute real OR-Tools CP-SAT / ALNS / Baseline solver
    try:
        outcome = _dispatch_algorithm(
            algorithm,
            bundle.instance,
            time_limit_seconds=float(allocated_seconds),
            seed=seed,
            hints=hints,
            allow_partial=allow_partial,
            on_checkpoint=on_checkpoint,
            should_cancel=check_cancel,
        )
    except Exception as exc:
        logger.exception("Solver run %s failed unexpectedly", run_code)
        with db_session() as conn:
            with conn.cursor() as cur:
                run_payload["termination_reason"] = f"Solver error: {exc}"
                r_key, r_blob = encrypt_row(cipher, "solver_runs", run_id, run_payload)
                cur.execute(
                    """
                    UPDATE solver_runs
                    SET status = 'FAILED',
                        completed_at = NOW(),
                        lease_expires_at = NULL,
                        encryption_key_id = %s,
                        encrypted_payload = %s
                    WHERE id = %s;
                    """,
                    (r_key, r_blob, run_id),
                )
        return "FAILED"

    if cancelled_flag or check_cancel():
        with db_session() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE solver_runs SET status = 'CANCELLED', completed_at = NOW(), lease_expires_at = NULL WHERE id = %s;",
                    (run_id,),
                )
                record_audit_event(
                    cur,
                    cipher,
                    None,
                    term_id=term_id,
                    action="SOLVER_RUN_CANCELLED",
                    resource_type="solver_run",
                    resource_id=run_id,
                    category="Solver",
                    description=f"Worker {worker_id} safely halted cancelled run {run_code}",
                )
        return "CANCELLED"

    # Independent hard-constraint validation (H01-H10)
    validator = IndependentScheduleValidator()
    report = validator.validate_schedule(bundle.instance, outcome.placements, allow_partial=allow_partial)

    final_status = outcome.status.value
    if outcome.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) and not report.is_valid:
        final_status = SolverStatus.UNKNOWN.value

    with db_session() as conn:
        with conn.cursor() as cur:
            if outcome.placements and final_status in ("OPTIMAL", "FEASIBLE"):
                cur.execute(
                    "SELECT COALESCE(MAX(revision), 0) AS max_rev FROM schedule_versions WHERE term_id = %s;",
                    (term_id,),
                )
                next_rev = int(cur.fetchone()["max_rev"]) + 1
                version_id = next_id(cur, "schedule_versions")
                v_key, v_blob = encrypt_row(
                    cipher,
                    "schedule_versions",
                    version_id,
                    {
                        "label": f"Draft v{next_rev} · {run_code} ({algorithm})",
                        "notes": outcome.termination_reason,
                        "total_penalty": outcome.objective.total_soft_penalty,
                    },
                )
                cur.execute(
                    """
                    INSERT INTO schedule_versions (
                        id, term_id, parent_version_id, solver_run_id, state, revision,
                        is_hard_validated, created_by, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, %s, 'Draft', %s, %s, %s, %s, %s);
                    """,
                    (
                        version_id,
                        term_id,
                        baseline_version_id,
                        run_id,
                        next_rev,
                        report.is_valid,
                        created_by,
                        v_key,
                        v_blob,
                    ),
                )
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

                    ev_id = next_id(cur, "schedule_events")
                    e_key, e_blob = encrypt_row(
                        cipher,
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
                            version_id,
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

            run_payload["termination_reason"] = outcome.termination_reason
            run_payload["best_bound"] = outcome.best_bound
            run_payload["objective_components"] = {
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
            }
            r_key, r_blob = encrypt_row(cipher, "solver_runs", run_id, run_payload)
            cur.execute(
                """
                UPDATE solver_runs
                SET status = %s,
                    solver_version = %s,
                    validated_hard_conflicts = %s,
                    is_independently_validated = %s,
                    completed_at = NOW(),
                    lease_expires_at = NULL,
                    encryption_key_id = %s,
                    encrypted_payload = %s
                WHERE id = %s;
                """,
                (
                    final_status,
                    outcome.solver_version,
                    report.hard_conflict_count,
                    report.is_valid,
                    r_key,
                    r_blob,
                    run_id,
                ),
            )
            record_audit_event(
                cur,
                cipher,
                None,
                term_id=term_id,
                action="SOLVER_RUN_COMPLETE",
                resource_type="solver_run",
                resource_id=run_id,
                category="Solver",
                description=(
                    f"OR-Tools worker completed {algorithm} run {run_code}: {final_status}, "
                    f"{report.hard_conflict_count} hard conflicts, penalty {outcome.objective.total_soft_penalty:.1f}"
                ),
            )

    logger.info(
        "Solver run %s completed %s (hard_conflicts=%d, penalty=%.1f)",
        run_code,
        final_status,
        report.hard_conflict_count,
        outcome.objective.total_soft_penalty,
    )
    return final_status


def _claim_next_experiment() -> int | None:
    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id
                FROM experiments
                WHERE status = 'Queued'
                ORDER BY created_at ASC, id ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1;
                """
            )
            row = cur.fetchone()
            if row is None:
                return None
            exp_id = int(row["id"])
            cur.execute("UPDATE experiments SET status = 'Running' WHERE id = %s;", (exp_id,))
            return exp_id


def _execute_experiment(
    exp_id: int,
    *,
    worker_id: str,
    cipher: AES256GCMCipher,
) -> str:
    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, term_id, encrypted_payload FROM experiments WHERE id = %s;", (exp_id,))
            row = cur.fetchone()
            if row is None:
                return "MISSING"
            term_id = int(row["term_id"])
            data = decrypt_row(cipher, "experiments", exp_id, row["encrypted_payload"])
            bundle = load_term_instance(cur, cipher, term_id)

    algorithms = list(data.get("algorithms", []))
    seeds = [int(s) for s in list(data.get("seeds", []))[:10]]
    per_run_budget = max(1.5, min(float(data.get("time_limit_seconds", 300)), 5.0))
    exp_code_label = str(data.get("code", f"EXP-{exp_id:03d}"))
    validator = IndependentScheduleValidator()

    for alg in algorithms:
        _, role_label = ALGORITHM_DISPLAY.get(alg, (alg, "Baseline"))
        for seed in seeds:
            with db_session() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT status FROM experiments WHERE id = %s;", (exp_id,))
                    st = cur.fetchone()
                    if st is None or st["status"] == "Failed":
                        return "CANCELLED"

            outcome = _dispatch_algorithm(
                alg,
                bundle.instance,
                time_limit_seconds=per_run_budget,
                seed=seed,
            )
            report = validator.validate_schedule(bundle.instance, outcome.placements)
            is_feas = outcome.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) and report.is_valid

            with db_session() as conn:
                with conn.cursor() as cur:
                    bid = next_id(cur, "benchmark_results")
                    b_key, b_blob = encrypt_row(
                        cipher,
                        "benchmark_results",
                        bid,
                        {
                            "role_label": role_label,
                            "total_penalty": outcome.objective.total_soft_penalty,
                            "runtime_seconds": outcome.elapsed_seconds,
                            "peak_ram_mb": 0,
                            "unassigned_count": outcome.objective.unassigned_count,
                        },
                    )
                    cur.execute(
                        """
                        INSERT INTO benchmark_results (
                            id, experiment_id, algorithm, paired_seed, is_feasible,
                            hard_conflicts, encryption_key_id, encrypted_payload
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        (bid, exp_id, alg, seed, is_feas, report.hard_conflict_count, b_key, b_blob),
                    )

    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE experiments SET status = 'Completed', completed_at = NOW() WHERE id = %s AND status = 'Running';",
                (exp_id,),
            )
            record_audit_event(
                cur,
                cipher,
                None,
                term_id=term_id,
                action="EXPERIMENT_COMPLETED",
                resource_type="experiment",
                resource_id=exp_id,
                category="Benchmarks",
                description=f"Worker {worker_id} completed real OR-Tools/GA benchmark {exp_code_label} ({len(algorithms)} methods × {len(seeds)} seeds)",
            )
    logger.info("Benchmark experiment %s completed with real solver executions", exp_code_label)
    return "Completed"


def process_one_job(
    *,
    worker_id: str | None = None,
    lease_seconds: int = 30,
    step_delay_seconds: float = 0.0,
) -> tuple[str, int, str] | None:
    """Claim and execute a single queued solver run or experiment."""
    wid = worker_id or f"{socket.gethostname()}-worker"
    cipher = get_cipher()

    run_id = _claim_next_solver_run(wid, lease_seconds)
    if run_id is not None:
        status = _execute_solver_run(
            run_id,
            worker_id=wid,
            lease_seconds=lease_seconds,
            cipher=cipher,
            step_delay_seconds=step_delay_seconds,
        )
        return ("solver_run", run_id, status)

    exp_id = _claim_next_experiment()
    if exp_id is not None:
        status = _execute_experiment(
            exp_id,
            worker_id=wid,
            cipher=cipher,
        )
        return ("experiment", exp_id, status)

    return None


def run_worker_loop(*, max_cycles: int | None = None, step_delay_seconds: float = 0.15) -> None:
    settings = get_settings()
    configure_logging(debug=settings.app_debug)
    worker_id = f"{socket.gethostname()}-worker"
    logger.info(
        "SchedWeave OR-Tools durable solver worker started (worker_id=%s, poll=%.1fs, lease=%ds)",
        worker_id,
        settings.worker_poll_interval_seconds,
        settings.worker_lease_seconds,
    )

    cycles = 0
    while max_cycles is None or cycles < max_cycles:
        try:
            outcome = process_one_job(
                worker_id=worker_id,
                lease_seconds=settings.worker_lease_seconds,
                step_delay_seconds=step_delay_seconds,
            )
        except Exception:
            logger.exception("Worker cycle failed; retrying after poll interval")
            outcome = None

        cycles += 1
        if max_cycles is not None and cycles >= max_cycles:
            break
        if outcome is None:
            time.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    run_worker_loop()
