from typing import Any

from fastapi import APIRouter

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import DisruptionCreate, RepairDiffItemRead, RepairRunCreate
from app.services.db_helpers import (
    DAY_NAMES,
    decrypt_row,
    encrypt_row,
    end_time_from_start,
    get_active_term_id,
    get_latest_version_row,
    next_id,
    record_audit_event,
    sha256_json,
    time_from_slot,
)
from app.solver.db_loader import load_term_instance, load_version_placements
from app.solver.dto import SolverStatus, resolve_meeting_hours_and_slots
from app.solver.repair import MinimalChangeRepairEngine, RepairSpec
from app.solver.validator import IndependentScheduleValidator

router = APIRouter(tags=["Disruptions & Minimal-Change Repair"])


def _compute_impact(
    cur: Any,
    cipher: CipherDep,
    baseline_version_id: int,
    disruption_type: str,
    affected_resource_ids: list[int],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    cur.execute(
        """
        SELECT id, offering_id, meeting_requirement_id, faculty_id, room_id,
               day_index, start_slot, duration_slots, is_pinned, is_unassigned, encrypted_payload
        FROM schedule_events
        WHERE version_id = %s AND is_unassigned = FALSE
        ORDER BY day_index ASC, start_slot ASC, id ASC;
        """,
        (baseline_version_id,),
    )
    all_events = [
        {**dict(row), "data": decrypt_row(cipher, "schedule_events", int(row["id"]), row["encrypted_payload"])}
        for row in cur.fetchall()
    ]
    affected_set = set(affected_resource_ids)
    impacted: list[dict[str, Any]] = []
    for ev in all_events:
        if disruption_type == "RoomClosure" and ev.get("room_id") in affected_set:
            impacted.append(ev)
        elif disruption_type == "FacultyUnavailable" and ev.get("faculty_id") in affected_set:
            impacted.append(ev)
        elif disruption_type == "SlotBlocked" and ev.get("day_index") in affected_set:
            impacted.append(ev)

    fac_ids = {ev["faculty_id"] for ev in impacted if ev.get("faculty_id") is not None}
    sections = {ev["data"].get("section") for ev in impacted if ev["data"].get("section")}
    room_ids = {ev["room_id"] for ev in impacted if ev.get("room_id") is not None}
    return impacted, {
        "affected_events": len(impacted),
        "affected_faculty": len(fac_ids),
        "affected_sections": len(sections),
        "affected_rooms": len(room_ids),
        "total_baseline_events": len(all_events),
    }


@router.get("/disruptions", summary="List declared disruptions and baseline repair context")
def list_disruptions(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        baseline = get_latest_version_row(cur, term_id, state="Published") or get_latest_version_row(cur, term_id)
        baseline_info = None
        if baseline:
            bid = int(baseline["id"])
            bdata = decrypt_row(cipher, "schedule_versions", bid, baseline["encrypted_payload"])
            cur.execute("SELECT COUNT(*) AS cnt FROM schedule_events WHERE version_id = %s;", (bid,))
            ev_cnt = int(cur.fetchone()["cnt"])
            baseline_info = {
                "id": bid,
                "state": str(baseline["state"]),
                "revision": int(baseline["revision"]),
                "label": str(bdata.get("label", f"{baseline['state']} v{baseline['revision']}")),
                "event_count": ev_cnt,
            }

        cur.execute("SELECT id, encrypted_payload FROM rooms WHERE is_active = TRUE ORDER BY id ASC;")
        rooms = [
            {"id": int(r["id"]), "code": str(decrypt_row(cipher, "rooms", int(r["id"]), r["encrypted_payload"])["code"])}
            for r in cur.fetchall()
        ]
        cur.execute("SELECT id, encrypted_payload FROM faculty ORDER BY id ASC;")
        faculty = [
            {"id": int(r["id"]), "full_name": str(decrypt_row(cipher, "faculty", int(r["id"]), r["encrypted_payload"])["full_name"])}
            for r in cur.fetchall()
        ]

        cur.execute(
            """
            SELECT id, term_id, baseline_version_id, disruption_type, status, encrypted_payload, created_at
            FROM disruptions
            WHERE term_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 20;
            """,
            (term_id,),
        )
        rows = cur.fetchall()

    disruptions: list[dict[str, Any]] = []
    for row in rows:
        did = int(row["id"])
        data = decrypt_row(cipher, "disruptions", did, row["encrypted_payload"])
        disruptions.append(
            {
                "id": did,
                "term_id": int(row["term_id"]),
                "baseline_version_id": int(row["baseline_version_id"]),
                "disruption_type": str(row["disruption_type"]),
                "status": str(row["status"]),
                "affected_resource_ids": data.get("affected_resource_ids", []),
                "max_moved_events": data.get("max_moved_events"),
                "notes": data.get("notes", ""),
                "impact": data.get("impact", {}),
                "created_at": row["created_at"].isoformat(),
            }
        )

    return {
        "term_id": term_id,
        "baseline": baseline_info,
        "rooms": rooms,
        "faculty": faculty,
        "disruptions": disruptions,
    }


@router.post("/disruptions", summary="Report room closure, faculty absence, or section change (PRD §13)")
def create_disruption(
    payload: DisruptionCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        term_id = payload.term_id or get_active_term_id(cur)
        impacted, impact = _compute_impact(
            cur,
            cipher,
            payload.baseline_version_id,
            payload.disruption_type,
            payload.affected_resource_ids,
        )
        did = next_id(cur, "disruptions")
        key_id, blob = encrypt_row(
            cipher,
            "disruptions",
            did,
            {
                "affected_resource_ids": payload.affected_resource_ids,
                "frozen_event_ids": payload.frozen_event_ids,
                "max_moved_events": payload.max_moved_events,
                "notes": payload.notes or "",
                "impact": impact,
            },
        )
        cur.execute(
            """
            INSERT INTO disruptions (
                id, term_id, baseline_version_id, disruption_type, status,
                reported_by, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, 'Open', %s, %s, %s);
            """,
            (did, term_id, payload.baseline_version_id, payload.disruption_type, principal.user_id, key_id, blob),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="DECLARE_DISRUPTION",
            resource_type="disruption",
            resource_id=did,
            category="Repair",
            description=f"Declared {payload.disruption_type} disruption affecting {impact['affected_events']} scheduled event(s)",
        )

    return {
        "id": did,
        "term_id": term_id,
        "baseline_version_id": payload.baseline_version_id,
        "disruption_type": payload.disruption_type,
        "status": "Open",
        "impact": impact,
        "affected_event_titles": [
            f"{ev['data'].get('course_code')} · {ev['data'].get('section')}" for ev in impacted
        ],
    }


@router.post("/repairs", summary="Run OR-Tools CP-SAT minimal-change repair with escalating radius (PRD §10.4, §13)")
def create_repair_run(
    payload: RepairRunCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, term_id, baseline_version_id, disruption_type, encrypted_payload
            FROM disruptions
            WHERE id = %s;
            """,
            (payload.disruption_id,),
        )
        dis_row = cur.fetchone()
        if dis_row is None:
            raise NotFoundError(f"Disruption {payload.disruption_id} not found.")
        term_id = int(dis_row["term_id"])
        dis_type = str(dis_row["disruption_type"])
        dis_data = decrypt_row(cipher, "disruptions", payload.disruption_id, dis_row["encrypted_payload"])
        affected_ids = {int(x) for x in dis_data.get("affected_resource_ids", [])}
        max_moved = dis_data.get("max_moved_events")

        baseline_placements = load_version_placements(cur, payload.baseline_version_id)
        if not baseline_placements:
            raise NotFoundError(f"Baseline schedule version {payload.baseline_version_id} has no events.")

        extra_rooms = affected_ids if dis_type == "RoomClosure" else None
        extra_fac = affected_ids if dis_type == "FacultyUnavailable" else None
        extra_days = affected_ids if dis_type == "SlotBlocked" else None

        bundle = load_term_instance(
            cur,
            cipher,
            term_id,
            extra_closed_room_ids=extra_rooms,
            extra_unavailable_faculty_ids=extra_fac,
            extra_blocked_days=extra_days,
        )

        disrupted_mids = frozenset(
            p.meeting_id
            for p in baseline_placements
            if (dis_type == "RoomClosure" and p.room_id in affected_ids)
            or (dis_type == "FacultyUnavailable" and p.faculty_id in affected_ids)
            or (dis_type == "SlotBlocked" and p.day_index in affected_ids)
        )

        spec = RepairSpec(
            baseline_placements=baseline_placements,
            frozen_meeting_ids=frozenset(int(x) for x in dis_data.get("frozen_event_ids", [])),
            disrupted_meeting_ids=disrupted_mids,
            max_moved_events=int(max_moved) if max_moved is not None else None,
        )
        engine = MinimalChangeRepairEngine()
        outcome = engine.repair(
            bundle.instance,
            spec,
            time_limit_seconds=min(float(payload.allocated_time_seconds), 20.0),
            seed=payload.seed,
        )
        validator = IndependentScheduleValidator()
        report = validator.validate_schedule(bundle.instance, outcome.placements)

        cur.execute(
            "SELECT id, policy_version_id, normalized_input_hash FROM schedule_instances WHERE term_id = %s ORDER BY id DESC LIMIT 1;",
            (term_id,),
        )
        inst = cur.fetchone()
        if inst is None:
            raise NotFoundError(f"No schedule instance found for term {term_id}.")
        instance_id = int(inst["id"])
        policy_id = int(inst["policy_version_id"])
        input_hash = str(inst["normalized_input_hash"])
        cur.execute("SELECT policy_hash FROM policies WHERE id = %s;", (policy_id,))
        p_row = cur.fetchone()
        policy_hash = str(p_row["policy_hash"]) if p_row else sha256_json({"policy_id": policy_id})

        run_id = next_id(cur, "solver_runs")
        run_code = f"RP-{842 + run_id:04d}"
        run_status = outcome.status.value
        run_key, run_blob = encrypt_row(
            cipher,
            "solver_runs",
            run_id,
            {
                "termination_reason": outcome.termination_reason,
                "objective_components": {
                    "moved_events": outcome.objective.moved_events,
                    "unassigned_count": outcome.objective.unassigned_count,
                    "total_soft_penalty": outcome.objective.total_soft_penalty,
                },
            },
        )
        cur.execute(
            """
            INSERT INTO solver_runs (
                id, run_code, term_id, instance_id, policy_version_id, baseline_version_id,
                algorithm, status, seed, allocated_time_seconds, solver_version,
                input_hash, policy_hash, validated_hard_conflicts, is_independently_validated,
                created_by, started_at, completed_at, encryption_key_id, encrypted_payload
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                'minimal_change_repair', %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, NOW(), NOW(), %s, %s
            );
            """,
            (
                run_id,
                run_code,
                term_id,
                instance_id,
                policy_id,
                payload.baseline_version_id,
                run_status,
                payload.seed,
                payload.allocated_time_seconds,
                outcome.solver_version,
                input_hash,
                policy_hash,
                report.hard_conflict_count,
                report.is_valid,
                principal.user_id,
                run_key,
                run_blob,
            ),
        )
        rm_id = next_id(cur, "run_metrics")
        rm_key, rm_blob = encrypt_row(
            cipher,
            "run_metrics",
            rm_id,
            {
                "operator": "minimal_change_repair",
                "candidate_obj": outcome.objective.total_soft_penalty,
                "best_obj": outcome.objective.total_soft_penalty,
                "reward": 5 if outcome.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) else 0,
                "message": outcome.termination_reason,
            },
        )
        cur.execute(
            """
            INSERT INTO run_metrics (
                id, solver_run_id, iteration, elapsed_seconds, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, 1, %s, %s, %s);
            """,
            (rm_id, run_id, outcome.elapsed_seconds, rm_key, rm_blob),
        )

        # Create candidate Draft schedule version with repaired events
        cur.execute("SELECT COALESCE(MAX(revision), 0) AS max_rev FROM schedule_versions WHERE term_id = %s;", (term_id,))
        next_rev = int(cur.fetchone()["max_rev"]) + 1
        cand_version_id = next_id(cur, "schedule_versions")
        cv_key, cv_blob = encrypt_row(
            cipher,
            "schedule_versions",
            cand_version_id,
            {"label": f"Repair Draft v{next_rev} · {run_code}", "notes": outcome.termination_reason},
        )
        cur.execute(
            """
            INSERT INTO schedule_versions (
                id, term_id, parent_version_id, solver_run_id, state, revision,
                is_hard_validated, created_by, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, 'Draft', %s, %s, %s, %s, %s);
            """,
            (cand_version_id, term_id, payload.baseline_version_id, run_id, next_rev, report.is_valid, principal.user_id, cv_key, cv_blob),
        )

        repaired_placements = outcome.placements if outcome.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) else baseline_placements
        moves = engine.classify_moves(spec, repaired_placements)

        def fmt_placement(p: Any) -> str:
            day_str = DAY_NAMES[p.day_index][:3] if p.day_index is not None else "TBA"
            t_str = time_from_slot(p.start_slot) if p.start_slot is not None else "TBA"
            if dis_type == "FacultyUnavailable":
                who = bundle.faculty_meta.get(p.faculty_id, {}).get("full_name", "TBA") if p.faculty_id else "TBA"
                return f"{day_str} {t_str} · {who}"
            rm = bundle.room_meta.get(p.room_id, {}).get("code", "TBA") if p.room_id else "TBA"
            return f"{day_str} {t_str} · {rm}"

        reason_forced = {
            "RoomClosure": "Room closure displacement",
            "FacultyUnavailable": "Faculty unavailability reassignment",
            "SlotBlocked": "Blocked teaching slot relocation",
        }.get(dis_type, "Disruption repair")

        diff_items: list[dict[str, str]] = []
        forced_count = 0
        ripple_count = 0
        for mv in moves:
            meta = bundle.meeting_meta.get(mv.meeting_id, {})
            title_label = f"{meta.get('course_code', '')} · {meta.get('section', '')}"
            reason = reason_forced if mv.kind == "Forced" else "Discretionary ripple to preserve feasibility"
            if mv.kind == "Forced":
                forced_count += 1
            else:
                ripple_count += 1
            rc_id = next_id(cur, "repair_changes")
            rc_payload = {
                "title": title_label,
                "before": fmt_placement(mv.before),
                "after": fmt_placement(mv.after),
                "reason": reason,
            }
            rc_key, rc_blob = encrypt_row(cipher, "repair_changes", rc_id, rc_payload)
            cur.execute(
                """
                INSERT INTO repair_changes (
                    id, disruption_id, solver_run_id, candidate_version_id,
                    change_kind, encryption_key_id, encrypted_payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s);
                """,
                (rc_id, payload.disruption_id, run_id, cand_version_id, mv.kind, rc_key, rc_blob),
            )
            diff_items.append({**rc_payload, "kind": mv.kind})

        meetings_by_id = {m.meeting_id: m for m in bundle.instance.meetings}
        faculty_by_id = {f.faculty_id: f for f in bundle.instance.faculty}
        for p in repaired_placements:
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
                    cand_version_id,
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

        preserved_count = max(0, len(baseline_placements) - len(diff_items))
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="RUN_REPAIR",
            resource_type="solver_run",
            resource_id=run_id,
            category="Repair",
            description=f"OR-Tools minimal-change repair {run_code}: {forced_count} forced, {ripple_count} ripple, {preserved_count} preserved",
        )

    return {
        "run_id": run_id,
        "run_code": run_code,
        "candidate_version_id": cand_version_id,
        "disruption_id": payload.disruption_id,
        "forced_count": forced_count,
        "ripple_count": ripple_count,
        "preserved_count": preserved_count,
        "diff": diff_items,
    }


@router.get("/repairs/{run_id}/diff", response_model=list[RepairDiffItemRead], summary="Inspect before/after repair diff and movement metrics (PRD §13)")
def get_repair_diff(
    run_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> list[RepairDiffItemRead]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, change_kind, encrypted_payload
            FROM repair_changes
            WHERE solver_run_id = %s
            ORDER BY id ASC;
            """,
            (run_id,),
        )
        rows = cur.fetchall()
    return [
        RepairDiffItemRead(
            title=str(d.get("title", "")),
            before=str(d.get("before", "")),
            after=str(d.get("after", "")),
            reason=str(d.get("reason", "")),
            kind=row["change_kind"],
        )
        for row in rows
        for d in [decrypt_row(cipher, "repair_changes", int(row["id"]), row["encrypted_payload"])]
    ]


@router.post("/repairs/{run_id}/approve", response_model=MessageResponse, summary="Approve repair candidate version and resolve disruption")
def approve_repair(
    run_id: int,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT disruption_id, candidate_version_id FROM repair_changes WHERE solver_run_id = %s LIMIT 1;",
            (run_id,),
        )
        rc = cur.fetchone()
        if rc is None:
            cur.execute("SELECT id, term_id FROM schedule_versions WHERE solver_run_id = %s LIMIT 1;", (run_id,))
            sv = cur.fetchone()
            if sv is None:
                raise NotFoundError(f"Repair run {run_id} not found.")
            cand_id = int(sv["id"])
            term_id = int(sv["term_id"])
            dis_id = None
        else:
            cand_id = int(rc["candidate_version_id"])
            dis_id = int(rc["disruption_id"])
            cur.execute("SELECT term_id FROM schedule_versions WHERE id = %s;", (cand_id,))
            term_id = int(cur.fetchone()["term_id"])

        cur.execute(
            "UPDATE schedule_versions SET state = 'Approved', revision = revision + 1, updated_at = NOW() WHERE id = %s;",
            (cand_id,),
        )
        if dis_id is not None:
            cur.execute("UPDATE disruptions SET status = 'Repaired', updated_at = NOW() WHERE id = %s;", (dis_id,))

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="APPROVE_REPAIR",
            resource_type="schedule_version",
            resource_id=cand_id,
            category="Repair",
            description=f"Approved OR-Tools minimal-change repair candidate version #{cand_id}",
        )
    return MessageResponse(message=f"Repair candidate version #{cand_id} approved.", scaffold=False)
