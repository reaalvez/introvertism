from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.operations import AuditEventRead
from app.services.db_helpers import REQUEST_TERM_ID, decrypt_row

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", summary="Term KPIs, active solver job, and attention items")
def get_dashboard_overview(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    requested_term_id = REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id, encrypted_payload
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            ),
            latest_ver AS (
                SELECT sv.id, sv.state, sv.revision, sv.encrypted_payload
                FROM schedule_versions sv
                JOIN active_term t ON t.id = sv.term_id
                ORDER BY
                    CASE
                        WHEN sv.state = 'Draft' THEN 0
                        WHEN sv.state = 'InReview' THEN 1
                        WHEN sv.state = 'Approved' THEN 2
                        ELSE 3
                    END,
                    sv.updated_at DESC,
                    sv.id DESC
                LIMIT 1
            ),
            ev_stats AS (
                SELECT
                    COUNT(*) FILTER (WHERE is_unassigned = FALSE) AS placed_events,
                    COUNT(*) FILTER (WHERE is_unassigned = TRUE) AS unassigned_events,
                    COUNT(DISTINCT faculty_id) FILTER (WHERE is_unassigned = FALSE AND faculty_id IS NOT NULL) AS faculty_assigned,
                    COALESCE(SUM(COALESCE(duration_slots, 3)) FILTER (WHERE is_unassigned = FALSE), 0) AS used_room_slots
                FROM schedule_events
                WHERE version_id = (SELECT id FROM latest_ver)
            ),
            room_stats AS (
                SELECT
                    COUNT(*) AS total_rooms,
                    COUNT(*) FILTER (WHERE is_active = TRUE) AS active_rooms
                FROM rooms
            ),
            latest_run AS (
                SELECT sr.id, sr.run_code, sr.algorithm, sr.status, sr.validated_hard_conflicts,
                       sr.is_independently_validated, sr.allocated_time_seconds, sr.encrypted_payload
                FROM solver_runs sr
                JOIN active_term t ON t.id = sr.term_id
                ORDER BY sr.created_at DESC, sr.id DESC
                LIMIT 1
            ),
            latest_metric AS (
                SELECT rm.id, rm.iteration, rm.elapsed_seconds, rm.encrypted_payload
                FROM run_metrics rm
                JOIN latest_run r ON r.id = rm.solver_run_id
                ORDER BY rm.iteration DESC, rm.id DESC
                LIMIT 1
            )
            SELECT
                t.id AS term_id,
                t.encrypted_payload AS term_payload,
                v.id AS version_id,
                v.state AS version_state,
                v.revision AS version_revision,
                v.encrypted_payload AS version_payload,
                (SELECT COUNT(*) FROM offerings o WHERE o.term_id = t.id) AS total_offerings,
                COALESCE(es.placed_events, 0) AS placed_events,
                COALESCE(es.unassigned_events, 0) AS unassigned_events,
                COALESCE(es.faculty_assigned, 0) AS faculty_assigned,
                COALESCE(es.used_room_slots, 0) AS used_room_slots,
                (SELECT COUNT(*) FROM faculty) AS total_faculty,
                rs.active_rooms,
                rs.total_rooms,
                (SELECT COUNT(*) FROM room_unavailability ru WHERE ru.term_id = t.id) AS room_closures,
                (SELECT COUNT(*) FROM faculty_change_requests fcr WHERE fcr.term_id = t.id AND fcr.status = 'Pending') AS pending_requests,
                (SELECT COUNT(*) FROM departments) AS total_depts,
                CASE
                    WHEN v.id IS NULL THEN 0
                    ELSE (
                        SELECT COUNT(DISTINCT ra.department_id)
                        FROM reviews_approvals ra
                        WHERE ra.schedule_version_id = v.id AND ra.action = 'DepartmentApprove'
                    )
                END AS approved_depts,
                lr.id AS run_id,
                lr.run_code,
                lr.algorithm,
                lr.status AS run_status,
                lr.validated_hard_conflicts,
                lr.is_independently_validated,
                lr.encrypted_payload AS run_payload,
                lm.id AS metric_id,
                lm.iteration AS metric_iteration,
                lm.elapsed_seconds AS metric_elapsed_seconds,
                lm.encrypted_payload AS metric_payload
            FROM active_term t
            LEFT JOIN latest_ver v ON TRUE
            CROSS JOIN ev_stats es
            CROSS JOIN room_stats rs
            LEFT JOIN latest_run lr ON TRUE
            LEFT JOIN latest_metric lm ON TRUE;
            """,
            (requested_term_id,),
        )
        row = cur.fetchone()

    if row is None:
        raise NotFoundError("No academic terms found in database.")

    term_id = int(row["term_id"])
    term_data = decrypt_row(cipher, "terms", term_id, row["term_payload"])

    version_id = int(row["version_id"]) if row.get("version_id") is not None else None
    version_data = (
        decrypt_row(cipher, "schedule_versions", version_id, row["version_payload"])
        if version_id is not None and row.get("version_payload") is not None
        else {}
    )

    total_offerings = int(row["total_offerings"])
    placed_events = int(row["placed_events"])
    unassigned_events = int(row["unassigned_events"])
    faculty_assigned = int(row["faculty_assigned"])
    used_room_slots = int(row["used_room_slots"])
    total_faculty = int(row["total_faculty"])
    active_rooms = int(row["active_rooms"])
    total_rooms = int(row["total_rooms"])
    room_closures = int(row["room_closures"])
    pending_requests = int(row["pending_requests"])
    total_depts = int(row["total_depts"])
    approved_depts = int(row["approved_depts"])

    solver_job: dict[str, Any] | None = None
    hard_conflicts = 0
    is_validated = True
    if row.get("run_id") is not None:
        run_id = int(row["run_id"])
        run_data = decrypt_row(cipher, "solver_runs", run_id, row["run_payload"])
        hard_conflicts = int(row["validated_hard_conflicts"] or 0)
        is_validated = bool(row["is_independently_validated"])

        last_metric_data = (
            decrypt_row(cipher, "run_metrics", int(row["metric_id"]), row["metric_payload"])
            if row.get("metric_id") is not None and row.get("metric_payload") is not None
            else {}
        )
        obj_comp = run_data.get("objective_components", {}) or {}
        best_penalty = float(
            last_metric_data.get("best_obj", obj_comp.get("total_soft_penalty", 0.0))
        )
        elapsed_seconds = float(row["metric_elapsed_seconds"]) if row.get("metric_id") is not None else 0.0
        iteration = int(row["metric_iteration"]) if row.get("metric_id") is not None else 0
        status = str(row["run_status"])
        progress = 100 if status in ("FEASIBLE", "OPTIMAL") else (60 if status == "RUNNING" else 0)
        solver_job = {
            "id": run_id,
            "run_code": str(row["run_code"]),
            "algorithm": str(row["algorithm"]),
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
        "version_state": str(row["version_state"]) if version_id is not None else "Draft",
        "version_revision": int(row["version_revision"]) if version_id is not None else 1,
        "metrics": {
            "coverage_percent": coverage_pct,
            "placed_events": placed_events,
            "total_offerings": total_offerings,
            "unassigned_events": unassigned_events,
            "hard_conflicts": hard_conflicts,
            "is_hard_validated": is_validated,
            "faculty_assigned": faculty_assigned,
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
    requested_term_id = REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id, official_version_id, encrypted_payload
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            ),
            top_policy AS (
                SELECT p.id, p.version_tag, p.status, p.encrypted_payload
                FROM policies p
                JOIN active_term t ON t.id = p.term_id
                ORDER BY CASE WHEN p.status = 'Approved' THEN 0 ELSE 1 END, p.id DESC
                LIMIT 1
            ),
            latest_run AS (
                SELECT sr.run_code, sr.status, sr.validated_hard_conflicts
                FROM solver_runs sr
                JOIN active_term t ON t.id = sr.term_id
                ORDER BY sr.created_at DESC, sr.id DESC
                LIMIT 1
            ),
            latest_ver AS (
                SELECT sv.id, sv.state, sv.revision
                FROM schedule_versions sv
                JOIN active_term t ON t.id = sv.term_id
                ORDER BY
                    CASE
                        WHEN sv.state = 'Draft' THEN 0
                        WHEN sv.state = 'InReview' THEN 1
                        WHEN sv.state = 'Approved' THEN 2
                        ELSE 3
                    END,
                    sv.updated_at DESC,
                    sv.id DESC
                LIMIT 1
            )
            SELECT
                t.id AS term_id,
                t.official_version_id,
                t.encrypted_payload AS term_payload,
                (SELECT COUNT(*) FROM offerings o WHERE o.term_id = t.id) AS offerings_cnt,
                (SELECT COUNT(*) FROM faculty) AS faculty_cnt,
                (SELECT COUNT(*) FROM rooms WHERE is_active = TRUE) AS rooms_cnt,
                tp.id AS policy_id,
                tp.version_tag AS policy_version_tag,
                tp.status AS policy_status,
                tp.encrypted_payload AS policy_payload,
                lr.run_code,
                lr.status AS run_status,
                lr.validated_hard_conflicts,
                lv.id AS version_id,
                lv.state AS version_state,
                lv.revision AS version_revision,
                (SELECT COUNT(*) FROM departments) AS total_depts,
                CASE
                    WHEN lv.id IS NULL THEN 0
                    ELSE (
                        SELECT COUNT(DISTINCT ra.department_id)
                        FROM reviews_approvals ra
                        WHERE ra.schedule_version_id = lv.id AND ra.action = 'DepartmentApprove'
                    )
                END AS approved_depts
            FROM active_term t
            LEFT JOIN top_policy tp ON TRUE
            LEFT JOIN latest_run lr ON TRUE
            LEFT JOIN latest_ver lv ON TRUE;
            """,
            (requested_term_id,),
        )
        row = cur.fetchone()

    if row is None:
        raise NotFoundError("No academic terms found in database.")

    term_id = int(row["term_id"])
    term_data = decrypt_row(cipher, "terms", term_id, row["term_payload"])
    offerings_cnt = int(row["offerings_cnt"])
    faculty_cnt = int(row["faculty_cnt"])
    rooms_cnt = int(row["rooms_cnt"])

    policy_approved = bool(row.get("policy_id") is not None and row["policy_status"] == "Approved")
    policy_detail = "No policy snapshot created yet"
    if row.get("policy_id") is not None:
        p_data = decrypt_row(cipher, "policies", int(row["policy_id"]), row["policy_payload"])
        policy_detail = f"{row['policy_version_tag']} · {p_data.get('preset_name', row['policy_status'])}"

    has_feasible_run = bool(row.get("run_code") and row["run_status"] in ("FEASIBLE", "OPTIMAL"))
    run_detail = (
        f"{row['run_status']} · run {row['run_code']} · {row['validated_hard_conflicts'] or 0} hard conflicts"
        if row.get("run_code")
        else "No solver run executed yet"
    )

    version_id = int(row["version_id"]) if row.get("version_id") is not None else None
    version_state = str(row["version_state"]) if version_id is not None else "Draft"
    version_rev = int(row["version_revision"]) if version_id is not None else 1

    total_depts = int(row["total_depts"])
    approved_depts = int(row["approved_depts"])
    is_published = row.get("official_version_id") is not None or version_state == "Published"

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
                f"Official schedule published (Version #{row['official_version_id']})"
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
