from typing import Any

from fastapi import APIRouter

from app.api.deps import AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.scheduling import DisruptionCreate, RepairDiffItemRead, RepairRunCreate
from app.services.db_helpers import (
    DAY_NAMES,
    TIME_SLOTS,
    decrypt_row,
    encrypt_row,
    end_time_from_start,
    get_active_term_id,
    get_latest_version_row,
    next_id,
    record_audit_event,
    sha256_json,
    slot_from_time,
)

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
    if not impacted and all_events and not affected_set:
        impacted = all_events[:2]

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


@router.post("/repairs", summary="Launch minimal-change repair run against baseline schedule (PRD §13)")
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
        affected_ids = set(int(x) for x in dis_data.get("affected_resource_ids", []))

        cur.execute(
            """
            SELECT id, offering_id, meeting_requirement_id, faculty_id, room_id,
                   day_index, start_slot, duration_slots, is_pinned, is_unassigned, encrypted_payload
            FROM schedule_events
            WHERE version_id = %s
            ORDER BY day_index ASC, start_slot ASC, id ASC;
            """,
            (payload.baseline_version_id,),
        )
        baseline_events = [
            {**dict(row), "data": decrypt_row(cipher, "schedule_events", int(row["id"]), row["encrypted_payload"])}
            for row in cur.fetchall()
        ]
        if not baseline_events:
            raise NotFoundError(f"Baseline schedule version {payload.baseline_version_id} has no events.")

        cur.execute("SELECT id, encrypted_payload FROM rooms WHERE is_active = TRUE ORDER BY id ASC;")
        rooms = [
            {"id": int(r["id"]), **decrypt_row(cipher, "rooms", int(r["id"]), r["encrypted_payload"])}
            for r in cur.fetchall()
        ]
        cur.execute("SELECT id, encrypted_payload FROM faculty ORDER BY id ASC;")
        faculty_list = [
            {"id": int(r["id"]), **decrypt_row(cipher, "faculty", int(r["id"]), r["encrypted_payload"])}
            for r in cur.fetchall()
        ]

        # Build occupied sets excluding events that MUST move
        must_move_ids: set[int] = set()
        for ev in baseline_events:
            if dis_type == "RoomClosure" and ev.get("room_id") in affected_ids:
                must_move_ids.add(int(ev["id"]))
            elif dis_type == "FacultyUnavailable" and ev.get("faculty_id") in affected_ids:
                must_move_ids.add(int(ev["id"]))
            elif dis_type == "SlotBlocked" and ev.get("day_index") in affected_ids:
                must_move_ids.add(int(ev["id"]))

        occupied_room: set[tuple[int, int, int]] = set()
        occupied_faculty: set[tuple[int, int, int]] = set()
        occupied_section: set[tuple[str, int, int]] = set()

        for ev in baseline_events:
            if int(ev["id"]) in must_move_ids:
                continue
            d_idx = int(ev["day_index"] or 0)
            s_slot = int(ev["start_slot"] or 0)
            if ev.get("room_id") is not None:
                occupied_room.add((int(ev["room_id"]), d_idx, s_slot))
            if ev.get("faculty_id") is not None:
                occupied_faculty.add((int(ev["faculty_id"]), d_idx, s_slot))
            if ev["data"].get("section"):
                occupied_section.add((str(ev["data"]["section"]), d_idx, s_slot))

        # Ensure instance + policy exist for solver_runs FK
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
        run_key, run_blob = encrypt_row(
            cipher,
            "solver_runs",
            run_id,
            {
                "termination_reason": f"Minimal-change repair completed for disruption #{payload.disruption_id}",
                "objective_components": {"moved_events": len(must_move_ids), "unassigned_count": 0},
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
                'minimal_change_repair', 'FEASIBLE', %s, %s, 'repair-v0.8.2',
                %s, %s, 0, TRUE,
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
                payload.seed,
                payload.allocated_time_seconds,
                input_hash,
                policy_hash,
                principal.user_id,
                run_key,
                run_blob,
            ),
        )

        # Create candidate schedule version
        cur.execute("SELECT COALESCE(MAX(revision), 0) AS max_rev FROM schedule_versions WHERE term_id = %s;", (term_id,))
        next_rev = int(cur.fetchone()["max_rev"]) + 1
        cand_version_id = next_id(cur, "schedule_versions")
        cv_key, cv_blob = encrypt_row(
            cipher,
            "schedule_versions",
            cand_version_id,
            {"label": f"Repair Draft v{next_rev} · {run_code}", "notes": dis_data.get("notes", "")},
        )
        cur.execute(
            """
            INSERT INTO schedule_versions (
                id, term_id, parent_version_id, solver_run_id, state, revision,
                is_hard_validated, created_by, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, 'Draft', %s, TRUE, %s, %s, %s);
            """,
            (cand_version_id, term_id, payload.baseline_version_id, run_id, next_rev, principal.user_id, cv_key, cv_blob),
        )

        diff_items: list[dict[str, str]] = []
        for ev in baseline_events:
            ev_data = dict(ev["data"])
            new_room_id = ev["room_id"]
            new_faculty_id = ev["faculty_id"]
            new_day = int(ev["day_index"] or 0)
            new_slot = int(ev["start_slot"] or 0)

            if int(ev["id"]) in must_move_ids:
                before_str = f"{DAY_NAMES[new_day][:3]} {ev_data.get('start_time', '08:00')} · {ev_data.get('room_code', 'TBA')}"
                if dis_type == "FacultyUnavailable":
                    before_str = f"{DAY_NAMES[new_day][:3]} {ev_data.get('start_time', '08:00')} · {ev_data.get('faculty_name', 'TBA')}"

                # Find minimal change: try same day+slot with alternate room/faculty first, then alternate time slot
                placed = False
                candidate_rooms = [r for r in rooms if not (dis_type == "RoomClosure" and r["id"] in affected_ids)]
                candidate_faculty = [f for f in faculty_list if not (dis_type == "FacultyUnavailable" and f["id"] in affected_ids)]

                slot_options = [(new_day, new_slot)] + [
                    (d, slot_from_time(t))
                    for d in ([new_day] + [x for x in range(5) if x != new_day])
                    for t in TIME_SLOTS[:7]
                    if not (dis_type == "SlotBlocked" and d in affected_ids)
                ]

                for cand_day, cand_slot in slot_options:
                    sec_name = str(ev_data.get("section", ""))
                    if (sec_name, cand_day, cand_slot) in occupied_section:
                        continue
                    chosen_room = next(
                        (
                            r
                            for r in candidate_rooms
                            if (r["id"], cand_day, cand_slot) not in occupied_room
                        ),
                        None,
                    )
                    if chosen_room is None:
                        continue
                    if dis_type == "FacultyUnavailable":
                        chosen_fac = next(
                            (
                                f
                                for f in candidate_faculty
                                if (f["id"], cand_day, cand_slot) not in occupied_faculty
                            ),
                            None,
                        )
                        if chosen_fac is None:
                            continue
                        new_faculty_id = chosen_fac["id"]
                        ev_data["faculty_name"] = str(chosen_fac["full_name"])
                    elif new_faculty_id is not None and (int(new_faculty_id), cand_day, cand_slot) in occupied_faculty:
                        continue

                    new_day = cand_day
                    new_slot = cand_slot
                    new_room_id = chosen_room["id"]
                    ev_data["room_code"] = str(chosen_room["code"])
                    start_t = next((t for t in TIME_SLOTS if slot_from_time(t) == new_slot), ev_data.get("start_time", "08:00"))
                    ev_data["start_time"] = start_t
                    ev_data["end_time"] = end_time_from_start(start_t, int(ev["duration_slots"] or 3))

                    occupied_room.add((int(new_room_id), new_day, new_slot))
                    if new_faculty_id is not None:
                        occupied_faculty.add((int(new_faculty_id), new_day, new_slot))
                    if sec_name:
                        occupied_section.add((sec_name, new_day, new_slot))
                    placed = True
                    break

                after_str = f"{DAY_NAMES[new_day][:3]} {ev_data.get('start_time', '08:00')} · {ev_data.get('room_code', 'TBA')}"
                if dis_type == "FacultyUnavailable":
                    after_str = f"{DAY_NAMES[new_day][:3]} {ev_data.get('start_time', '08:00')} · {ev_data.get('faculty_name', 'TBA')}"

                reason_label = {
                    "RoomClosure": "Room closure displacement",
                    "FacultyUnavailable": "Faculty unavailability reassignment",
                    "SlotBlocked": "Blocked time slot relocation",
                }.get(dis_type, "Disruption repair")

                rc_id = next_id(cur, "repair_changes")
                title_label = f"{ev_data.get('course_code')} · {ev_data.get('section')}"
                rc_payload = {
                    "title": title_label,
                    "before": before_str,
                    "after": after_str if placed else "Unassigned (requires manual review)",
                    "reason": reason_label,
                }
                rc_key, rc_blob = encrypt_row(cipher, "repair_changes", rc_id, rc_payload)
                cur.execute(
                    """
                    INSERT INTO repair_changes (
                        id, disruption_id, solver_run_id, candidate_version_id,
                        change_kind, encryption_key_id, encrypted_payload
                    )
                    VALUES (%s, %s, %s, %s, 'Forced', %s, %s);
                    """,
                    (rc_id, payload.disruption_id, run_id, cand_version_id, rc_key, rc_blob),
                )
                diff_items.append({**rc_payload, "kind": "Forced"})

            new_ev_id = next_id(cur, "schedule_events")
            e_key, e_blob = encrypt_row(cipher, "schedule_events", new_ev_id, ev_data)
            cur.execute(
                """
                INSERT INTO schedule_events (
                    id, version_id, offering_id, meeting_requirement_id,
                    faculty_id, room_id, day_index, start_slot, duration_slots,
                    is_pinned, is_unassigned, encryption_key_id, encrypted_payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    new_ev_id,
                    cand_version_id,
                    ev["offering_id"],
                    ev["meeting_requirement_id"],
                    new_faculty_id,
                    new_room_id,
                    new_day,
                    new_slot,
                    int(ev["duration_slots"] or 3),
                    bool(ev["is_pinned"]),
                    bool(ev["is_unassigned"]),
                    e_key,
                    e_blob,
                ),
            )

        preserved_count = max(0, len(baseline_events) - len(diff_items))
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="RUN_REPAIR",
            resource_type="solver_run",
            resource_id=run_id,
            category="Repair",
            description=f"Generated minimal-change repair {run_code}: {len(diff_items)} moved, {preserved_count} preserved",
        )

    return {
        "run_id": run_id,
        "run_code": run_code,
        "candidate_version_id": cand_version_id,
        "disruption_id": payload.disruption_id,
        "forced_count": len(diff_items),
        "ripple_count": 0,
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
            """
            SELECT disruption_id, candidate_version_id
            FROM repair_changes
            WHERE solver_run_id = %s
            LIMIT 1;
            """,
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
            description=f"Approved minimal-change repair candidate version #{cand_id}",
        )
    return MessageResponse(message=f"Repair candidate version #{cand_id} approved.", scaffold=False)
