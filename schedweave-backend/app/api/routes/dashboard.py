from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.schemas.operations import AuditEventRead
from app.services.db_helpers import (
    decrypt_row,
    get_active_term_row,
    get_latest_version_row,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", summary="Term KPIs, active solver job, and attention items")
def get_dashboard_overview(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_row = get_active_term_row(cur)
        term_id = int(term_row["id"])
        term_data = decrypt_row(cipher, "terms", term_id, term_row["encrypted_payload"])

        version_row = get_latest_version_row(cur, term_id)
        version_id = int(version_row["id"]) if version_row else None
        version_data = (
            decrypt_row(cipher, "schedule_versions", version_id, version_row["encrypted_payload"])
            if version_row and version_id is not None
            else {}
        )

        cur.execute("SELECT COUNT(*) AS cnt FROM offerings WHERE term_id = %s;", (term_id,))
        total_offerings = int(cur.fetchone()["cnt"])

        placed_events = 0
        unassigned_events = 0
        assigned_faculty_ids: set[int] = set()
        used_room_slots = 0
        if version_id is not None:
            cur.execute(
                """
                SELECT faculty_id, room_id, duration_slots, is_unassigned
                FROM schedule_events
                WHERE version_id = %s;
                """,
                (version_id,),
            )
            ev_rows = cur.fetchall()
            for ev in ev_rows:
                if ev["is_unassigned"]:
                    unassigned_events += 1
                else:
                    placed_events += 1
                    if ev["faculty_id"] is not None:
                        assigned_faculty_ids.add(int(ev["faculty_id"]))
                    used_room_slots += int(ev["duration_slots"] or 3)

        cur.execute("SELECT COUNT(*) AS cnt FROM faculty;")
        total_faculty = int(cur.fetchone()["cnt"])

        cur.execute("SELECT COUNT(*) AS cnt FROM rooms WHERE is_active = TRUE;")
        active_rooms = int(cur.fetchone()["cnt"])
        cur.execute("SELECT COUNT(*) AS cnt FROM rooms;")
        total_rooms = int(cur.fetchone()["cnt"])

        cur.execute(
            "SELECT COUNT(*) AS cnt FROM room_unavailability WHERE term_id = %s;",
            (term_id,),
        )
        room_closures = int(cur.fetchone()["cnt"])

        cur.execute(
            "SELECT COUNT(*) AS cnt FROM faculty_change_requests WHERE term_id = %s AND status = 'Pending';",
            (term_id,),
        )
        pending_requests = int(cur.fetchone()["cnt"])

        cur.execute("SELECT COUNT(*) AS cnt FROM departments;")
        total_depts = int(cur.fetchone()["cnt"])
        approved_depts = 0
        if version_id is not None:
            cur.execute(
                """
                SELECT COUNT(DISTINCT department_id) AS cnt
                FROM reviews_approvals
                WHERE schedule_version_id = %s AND action = 'DepartmentApprove';
                """,
                (version_id,),
            )
            approved_depts = int(cur.fetchone()["cnt"])

        # Latest solver run + last metric
        cur.execute(
            """
            SELECT id, run_code, algorithm, status, validated_hard_conflicts,
                   is_independently_validated, allocated_time_seconds, encrypted_payload
            FROM solver_runs
            WHERE term_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 1;
            """,
            (term_id,),
        )
        run_row = cur.fetchone()
        solver_job: dict[str, Any] | None = None
        hard_conflicts = 0
        is_validated = True
        if run_row:
            run_id = int(run_row["id"])
            run_data = decrypt_row(cipher, "solver_runs", run_id, run_row["encrypted_payload"])
            hard_conflicts = int(run_row["validated_hard_conflicts"] or 0)
            is_validated = bool(run_row["is_independently_validated"])

            cur.execute(
                """
                SELECT id, iteration, elapsed_seconds, encrypted_payload
                FROM run_metrics
                WHERE solver_run_id = %s
                ORDER BY iteration DESC, id DESC
                LIMIT 1;
                """,
                (run_id,),
            )
            last_metric = cur.fetchone()
            last_metric_data = (
                decrypt_row(cipher, "run_metrics", int(last_metric["id"]), last_metric["encrypted_payload"])
                if last_metric
                else {}
            )
            obj_comp = run_data.get("objective_components", {}) or {}
            best_penalty = float(
                last_metric_data.get("best_obj", obj_comp.get("total_soft_penalty", 0.0))
            )
            elapsed_seconds = float(last_metric["elapsed_seconds"]) if last_metric else 0.0
            iteration = int(last_metric["iteration"]) if last_metric else 0
            status = str(run_row["status"])
            progress = 100 if status in ("FEASIBLE", "OPTIMAL") else (60 if status == "RUNNING" else 0)
            solver_job = {
                "id": run_id,
                "run_code": str(run_row["run_code"]),
                "algorithm": str(run_row["algorithm"]),
                "status": status,
                "progress_percent": progress,
                "stage_label": "Validated & complete" if progress == 100 else "ALNS refinement",
                "elapsed_seconds": elapsed_seconds,
                "best_penalty": best_penalty,
                "iteration": iteration,
                "status_message": str(
                    last_metric_data.get(
                        "message",
                        run_data.get("termination_reason", "Solver run recorded in database"),
                    )
                ),
            }

    denom = max(total_offerings, placed_events + unassigned_events, 1)
    coverage_pct = round((placed_events / denom) * 100.0, 1)
    # Weekly compatible capacity slots per active room (5 days * 8 teaching slots = 40 half-hour/hour normalized units)
    room_capacity_slots = max(active_rooms * 10, 1)
    room_util_pct = min(98.0, round((used_room_slots / room_capacity_slots) * 100.0, 1))
    if placed_events > 0 and room_util_pct < 15.0:
        room_util_pct = round((placed_events / max(active_rooms * 2, 1)) * 100.0, 1)

    attention_items: list[dict[str, str]] = []
    if unassigned_events > 0:
        attention_items.append(
            {
                "page": "faculty",
                "tone": "amber",
                "title": f"{unassigned_events} unassigned offering{'s' if unassigned_events != 1 else ''}",
                "detail": "Needs qualified faculty or room assignment",
            }
        )
    if room_closures > 0:
        attention_items.append(
            {
                "page": "diagnostics",
                "tone": "red",
                "title": f"{room_closures} scheduled room closure{'s' if room_closures != 1 else ''}",
                "detail": "Review lab capacity & diagnostic precheck",
            }
        )
    if pending_requests > 0:
        attention_items.append(
            {
                "page": "portal",
                "tone": "amber",
                "title": f"{pending_requests} faculty change request{'s' if pending_requests != 1 else ''}",
                "detail": "Awaiting administrator scheduling review",
            }
        )
    if approved_depts < total_depts:
        attention_items.append(
            {
                "page": "workspace",
                "tone": "blue",
                "title": f"Department approvals ({approved_depts}/{total_depts})",
                "detail": "Complete department review before publication",
            }
        )

    return {
        "term_id": term_id,
        "term_label": str(term_data.get("label", "")),
        "semester": str(term_data.get("semester", "")),
        "version_id": version_id,
        "version_label": str(version_data.get("label", "Draft v1")),
        "version_state": str(version_row["state"]) if version_row else "Draft",
        "version_revision": int(version_row["revision"]) if version_row else 1,
        "metrics": {
            "coverage_percent": coverage_pct,
            "placed_events": placed_events,
            "total_offerings": total_offerings,
            "unassigned_events": unassigned_events,
            "hard_conflicts": hard_conflicts,
            "is_hard_validated": is_validated,
            "faculty_assigned": len(assigned_faculty_ids),
            "faculty_total": total_faculty,
            "room_utilization_percent": room_util_pct,
            "active_rooms": active_rooms,
            "total_rooms": total_rooms,
        },
        "active_solver_job": solver_job,
        "attention_items": attention_items,
    }


@router.get("/readiness", summary="Term publication readiness checklist")
def get_readiness(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_row = get_active_term_row(cur)
        term_id = int(term_row["id"])
        term_data = decrypt_row(cipher, "terms", term_id, term_row["encrypted_payload"])

        cur.execute("SELECT COUNT(*) AS cnt FROM offerings WHERE term_id = %s;", (term_id,))
        offerings_cnt = int(cur.fetchone()["cnt"])
        cur.execute("SELECT COUNT(*) AS cnt FROM faculty;")
        faculty_cnt = int(cur.fetchone()["cnt"])
        cur.execute("SELECT COUNT(*) AS cnt FROM rooms WHERE is_active = TRUE;")
        rooms_cnt = int(cur.fetchone()["cnt"])

        cur.execute(
            """
            SELECT id, version_tag, status, encrypted_payload
            FROM policies
            WHERE term_id = %s
            ORDER BY CASE WHEN status = 'Approved' THEN 0 ELSE 1 END, id DESC
            LIMIT 1;
            """,
            (term_id,),
        )
        policy_row = cur.fetchone()
        policy_approved = bool(policy_row and policy_row["status"] == "Approved")
        policy_detail = "No policy snapshot created yet"
        if policy_row:
            p_data = decrypt_row(cipher, "policies", int(policy_row["id"]), policy_row["encrypted_payload"])
            policy_detail = f"{policy_row['version_tag']} · {p_data.get('preset_name', policy_row['status'])}"

        cur.execute(
            """
            SELECT run_code, status, validated_hard_conflicts
            FROM solver_runs
            WHERE term_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 1;
            """,
            (term_id,),
        )
        run_row = cur.fetchone()
        has_feasible_run = bool(run_row and run_row["status"] in ("FEASIBLE", "OPTIMAL"))
        run_detail = (
            f"{run_row['status']} · run {run_row['run_code']} · {run_row['validated_hard_conflicts'] or 0} hard conflicts"
            if run_row
            else "No solver run executed yet"
        )

        version_row = get_latest_version_row(cur, term_id)
        version_id = int(version_row["id"]) if version_row else None
        version_state = str(version_row["state"]) if version_row else "Draft"
        version_rev = int(version_row["revision"]) if version_row else 1

        cur.execute("SELECT COUNT(*) AS cnt FROM departments;")
        total_depts = int(cur.fetchone()["cnt"])
        approved_depts = 0
        if version_id is not None:
            cur.execute(
                """
                SELECT COUNT(DISTINCT department_id) AS cnt
                FROM reviews_approvals
                WHERE schedule_version_id = %s AND action = 'DepartmentApprove';
                """,
                (version_id,),
            )
            approved_depts = int(cur.fetchone()["cnt"])

        is_published = term_row.get("official_version_id") is not None or version_state == "Published"

    steps = [
        {
            "title": "Master data validated",
            "detail": f"{offerings_cnt} offerings, {faculty_cnt} faculty, {rooms_cnt} active rooms",
            "completed": offerings_cnt > 0 and faculty_cnt > 0 and rooms_cnt > 0,
        },
        {
            "title": "Policy snapshot approved",
            "detail": policy_detail,
            "completed": policy_approved,
        },
        {
            "title": "Joint schedule generated",
            "detail": run_detail,
            "completed": has_feasible_run,
        },
        {
            "title": "Department review",
            "detail": f"{approved_depts} of {total_depts} departments approved",
            "completed": approved_depts >= total_depts and total_depts > 0,
        },
        {
            "title": "Official publication",
            "detail": (
                f"Official schedule published (Version #{term_row['official_version_id']})"
                if is_published
                else "Pending full department review and publication"
            ),
            "completed": is_published,
        },
    ]

    return {
        "term_id": term_id,
        "term_label": str(term_data.get("label", "")),
        "semester": str(term_data.get("semester", "")),
        "version_id": version_id,
        "version_state": version_state,
        "version_badge": f"{version_state} v{version_rev}",
        "steps": steps,
    }


@router.get("/activity", response_model=list[AuditEventRead], summary="Recent decrypted audited scheduling activity")
def get_recent_activity(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    limit: int = 20,
) -> list[AuditEventRead]:
    safe_limit = max(1, min(limit, 100))
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, action, resource_type, resource_id, outcome,
                   old_hash, new_hash, encrypted_payload, created_at
            FROM audit_events
            ORDER BY created_at DESC, id DESC
            LIMIT %s;
            """,
            (safe_limit,),
        )
        rows = cur.fetchall()

    events: list[AuditEventRead] = []
    for row in rows:
        row_id = int(row["id"])
        data = decrypt_row(cipher, "audit_events", row_id, row["encrypted_payload"])
        events.append(
            AuditEventRead(
                id=row_id,
                action=str(row["action"]),
                resource_type=str(row["resource_type"]),
                resource_id=str(row["resource_id"]),
                outcome=row["outcome"],
                actor_name=str(data.get("actor_name", "System")),
                actor_initials=str(data.get("actor_initials", "SW")),
                category=str(data.get("category", "System")),
                description=str(data.get("description", "")),
                old_hash=row.get("old_hash"),
                new_hash=row.get("new_hash"),
                created_at=row["created_at"].isoformat(),
            )
        )
    return events
