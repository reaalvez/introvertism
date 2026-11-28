from statistics import mean
from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.services.db_helpers import (
    DAY_NAMES,
    REQUEST_TERM_ID,
    TIME_SLOTS,
    decrypt_row,
    slot_from_time,
)

router = APIRouter(prefix="/analytics", tags=["Analytics & Visualizations"])


def _compute_faculty_loads(
    cur: Any,
    cipher: CipherDep,
    version_id: int | None,
) -> list[dict[str, Any]]:
    cur.execute("SELECT id, encrypted_payload FROM faculty ORDER BY id ASC;")
    faculty_rows = cur.fetchall()

    loads: dict[int, float] = {}
    if version_id is not None:
        cur.execute(
            """
            SELECT agg.faculty_id, agg.course_id, agg.cnt, c.encrypted_payload AS course_payload
            FROM (
                SELECT faculty_id, course_id, COUNT(*) AS cnt
                FROM (
                    SELECT DISTINCT se.faculty_id, se.offering_id, o.course_id
                    FROM schedule_events se
                    LEFT JOIN offerings o ON o.id = se.offering_id
                    WHERE se.version_id = %s AND se.is_unassigned = FALSE AND se.faculty_id IS NOT NULL
                ) d
                GROUP BY faculty_id, course_id
            ) agg
            LEFT JOIN courses c ON c.id = agg.course_id;
            """,
            (version_id,),
        )
        course_units_cache: dict[int, float] = {}
        for ev in cur.fetchall():
            fid = int(ev["faculty_id"])
            cid = int(ev["course_id"]) if ev.get("course_id") is not None else None
            if cid is not None and ev.get("course_payload") is not None:
                units = course_units_cache.get(cid)
                if units is None:
                    units = float(decrypt_row(cipher, "courses", cid, ev["course_payload"]).get("units", 3.0))
                    course_units_cache[cid] = units
            else:
                units = 3.0
            loads[fid] = loads.get(fid, 0.0) + units * int(ev["cnt"])

    items: list[dict[str, Any]] = []
    for row in faculty_rows:
        fid = int(row["id"])
        data = decrypt_row(cipher, "faculty", fid, row["encrypted_payload"])
        items.append(
            {
                "faculty_id": fid,
                "name": str(data["full_name"]),
                "initials": str(data.get("initials", "FA")),
                "units": round(loads.get(fid, 0.0), 1),
                "max_units": float(data.get("max_units", 18.0)),
            }
        )
    return items


@router.get("/summary", summary="Schedule quality, coverage, and fairness KPIs")
def get_analytics_summary(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    version_id: int | None = None,
) -> dict[str, Any]:
    requested_term_id = REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            ),
            chosen_ver AS (
                SELECT sv.id, sv.term_id, sv.solver_run_id, sv.state, sv.revision
                FROM schedule_versions sv
                JOIN active_term t ON t.id = sv.term_id OR sv.id = %s
                ORDER BY
                    COALESCE(sv.id = %s, FALSE) DESC,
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
            ev_agg AS (
                SELECT
                    COUNT(*) FILTER (WHERE is_unassigned = FALSE) AS placed,
                    COUNT(*) FILTER (WHERE is_unassigned = TRUE) AS unassigned,
                    COUNT(*) FILTER (WHERE is_unassigned = FALSE AND COALESCE(day_index, 0) = 0) AS d0,
                    COUNT(*) FILTER (WHERE is_unassigned = FALSE AND COALESCE(day_index, 0) = 1) AS d1,
                    COUNT(*) FILTER (WHERE is_unassigned = FALSE AND COALESCE(day_index, 0) = 2) AS d2,
                    COUNT(*) FILTER (WHERE is_unassigned = FALSE AND COALESCE(day_index, 0) = 3) AS d3,
                    COUNT(*) FILTER (WHERE is_unassigned = FALSE AND COALESCE(day_index, 0) = 4) AS d4
                FROM schedule_events
                WHERE version_id = (SELECT id FROM chosen_ver)
            )
            SELECT
                t.id AS term_id,
                v.id AS version_id,
                v.solver_run_id,
                sr.run_code,
                sr.encrypted_payload AS run_payload,
                (SELECT COUNT(*) FROM offerings o WHERE o.term_id = t.id) AS total_offerings,
                (SELECT COUNT(*) FROM rooms WHERE is_active = TRUE) AS active_rooms,
                ea.placed, ea.unassigned, ea.d0, ea.d1, ea.d2, ea.d3, ea.d4
            FROM active_term t
            LEFT JOIN chosen_ver v ON TRUE
            LEFT JOIN solver_runs sr ON sr.id = v.solver_run_id
            CROSS JOIN ev_agg ea;
            """,
            (requested_term_id, version_id, version_id),
        )
        ctx = cur.fetchone()
        if ctx is None:
            raise NotFoundError("No academic terms found in database.")

        term_id = int(ctx["term_id"])
        vid = int(ctx["version_id"]) if ctx.get("version_id") is not None else None

        cur.execute(
            """
            SELECT id, state, revision, encrypted_payload
            FROM schedule_versions
            WHERE term_id = %s
            ORDER BY updated_at DESC, id DESC;
            """,
            (term_id,),
        )
        versions = [
            {
                "id": int(r["id"]),
                "state": str(r["state"]),
                "revision": int(r["revision"]),
                "label": str(decrypt_row(cipher, "schedule_versions", int(r["id"]), r["encrypted_payload"]).get("label", f"{r['state']} v{r['revision']}")),
            }
            for r in cur.fetchall()
        ]

        total_offerings = int(ctx["total_offerings"])
        placed = int(ctx["placed"])
        unassigned = int(ctx["unassigned"])
        day_counts: dict[int, int] = {
            0: int(ctx["d0"]),
            1: int(ctx["d1"]),
            2: int(ctx["d2"]),
            3: int(ctx["d3"]),
            4: int(ctx["d4"]),
        }
        active_rooms = max(1, int(ctx["active_rooms"]))

        faculty_loads = _compute_faculty_loads(cur, cipher, vid)
        unit_vals = [f["units"] for f in faculty_loads] or [0.0]
        mean_load = round(mean(unit_vals), 1)
        mad_units = round(mean([abs(u - mean_load) for u in unit_vals]), 1)

        soft_penalty = 0.0
        run_code = "—"
        if ctx.get("solver_run_id") is not None and ctx.get("run_payload") is not None:
            rid = int(ctx["solver_run_id"])
            run_code = str(ctx["run_code"])
            rdata = decrypt_row(cipher, "solver_runs", rid, ctx["run_payload"])
            comp = rdata.get("objective_components") or {}
            soft_penalty = float(comp.get("total_weighted_penalty", comp.get("total_soft_penalty", 0.0)))

    denom = max(total_offerings, placed + unassigned, 1)
    coverage_pct = round((placed / denom) * 100.0, 1)
    peak_day_idx = max(day_counts, key=lambda d: day_counts[d])
    peak_day_pct = min(98, round((day_counts[peak_day_idx] / active_rooms) * 100)) if day_counts[peak_day_idx] > 0 else 0
    avg_room_util = min(98.0, round((placed / max(active_rooms * 2, 1)) * 100.0, 1))

    return {
        "term_id": term_id,
        "version_id": vid,
        "versions": versions,
        "coverage_percent": coverage_pct,
        "placed_count": placed,
        "unassigned_count": unassigned,
        "total_offerings": total_offerings,
        "mean_faculty_load": mean_load,
        "mad_units": mad_units,
        "room_utilization_percent": avg_room_util,
        "peak_day": DAY_NAMES[peak_day_idx],
        "peak_day_percent": peak_day_pct,
        "soft_penalty": round(soft_penalty, 1),
        "solver_run_code": run_code,
    }


@router.get("/workload", summary="Faculty workload distribution, MAD, and Gini fairness metrics")
def get_workload_analytics(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    version_id: int | None = None,
) -> dict[str, Any]:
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
            SELECT sv.id AS version_id
            FROM schedule_versions sv
            JOIN active_term t ON t.id = sv.term_id OR sv.id = %s
            ORDER BY
                COALESCE(sv.id = %s, FALSE) DESC,
                CASE
                    WHEN sv.state = 'Draft' THEN 0
                    WHEN sv.state = 'InReview' THEN 1
                    WHEN sv.state = 'Approved' THEN 2
                    ELSE 3
                END,
                sv.updated_at DESC,
                sv.id DESC
            LIMIT 1;
            """,
            (requested_term_id, version_id, version_id),
        )
        row = cur.fetchone()
        vid = int(row["version_id"]) if row else None
        faculty_loads = _compute_faculty_loads(cur, cipher, vid)

    vals = [f["units"] for f in faculty_loads] or [0.0]
    mean_u = round(mean(vals), 1)
    mad_u = round(mean([abs(v - mean_u) for v in vals]), 2)
    total = sum(vals)
    if total > 0 and len(vals) > 1:
        diff_sum = sum(abs(a - b) for a in vals for b in vals)
        gini = round(diff_sum / (2 * len(vals) * total), 3)
    else:
        gini = 0.0

    return {
        "version_id": vid,
        "mean_units": mean_u,
        "mad_units": mad_u,
        "gini": gini,
        "faculty": faculty_loads,
    }


@router.get("/room-utilization", summary="Room utilization heatmap and percentages")
def get_room_utilization(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    version_id: int | None = None,
) -> dict[str, Any]:
    requested_term_id = REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            ),
            chosen_ver AS (
                SELECT sv.id
                FROM schedule_versions sv
                JOIN active_term t ON t.id = sv.term_id OR sv.id = %s
                ORDER BY
                    COALESCE(sv.id = %s, FALSE) DESC,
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
            occ AS (
                SELECT day_index, COALESCE(start_slot, 0) AS start_slot, COUNT(*) AS cnt
                FROM schedule_events
                WHERE version_id = (SELECT id FROM chosen_ver)
                  AND is_unassigned = FALSE
                  AND day_index IS NOT NULL
                GROUP BY day_index, COALESCE(start_slot, 0)
            )
            SELECT
                (SELECT id FROM chosen_ver) AS version_id,
                (SELECT COUNT(*) FROM rooms WHERE is_active = TRUE) AS active_rooms,
                o.day_index,
                o.start_slot,
                o.cnt
            FROM occ o
            RIGHT JOIN (SELECT 1) dummy ON TRUE;
            """,
            (requested_term_id, version_id, version_id),
        )
        rows = cur.fetchall()

    vid = int(rows[0]["version_id"]) if rows and rows[0].get("version_id") is not None else None
    active_rooms = max(1, int(rows[0]["active_rooms"])) if rows else 1
    occupied: dict[tuple[int, int], int] = {}
    for row in rows:
        if row.get("day_index") is not None:
            occupied[(int(row["day_index"]), int(row["start_slot"]))] = int(row["cnt"])

    slots_subset = list(TIME_SLOTS[:6])
    grid: list[dict[str, Any]] = []
    for day_idx in range(5):
        row_values: list[int] = []
        for t in slots_subset:
            slot_num = slot_from_time(t)
            cnt = occupied.get((day_idx, slot_num), 0)
            pct = min(100, round((cnt / active_rooms) * 100))
            row_values.append(pct)
        grid.append({"day": DAY_NAMES[day_idx], "slots": row_values})

    return {
        "version_id": vid,
        "time_labels": slots_subset,
        "active_rooms": active_rooms,
        "days": grid,
    }


@router.get("/conflict-heatmap", summary="Day x time conflict heatmap and solver objective trace")
def get_conflict_heatmap(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    version_id: int | None = None,
) -> dict[str, Any]:
    requested_term_id = REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH active_term AS (
                SELECT id
                FROM terms
                ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                LIMIT 1
            ),
            chosen_ver AS (
                SELECT sv.solver_run_id
                FROM schedule_versions sv
                JOIN active_term t ON t.id = sv.term_id OR sv.id = %s
                ORDER BY
                    COALESCE(sv.id = %s, FALSE) DESC,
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
            target_run AS (
                SELECT sr.id, sr.run_code
                FROM solver_runs sr
                WHERE sr.id = COALESCE(
                    (SELECT solver_run_id FROM chosen_ver),
                    (
                        SELECT sr2.id
                        FROM solver_runs sr2
                        JOIN active_term t ON t.id = sr2.term_id
                        ORDER BY sr2.created_at DESC, sr2.id DESC
                        LIMIT 1
                    )
                )
                LIMIT 1
            )
            SELECT
                tr.id AS run_id,
                tr.run_code,
                rm.id AS metric_id,
                rm.iteration,
                rm.elapsed_seconds,
                rm.encrypted_payload
            FROM target_run tr
            LEFT JOIN run_metrics rm ON rm.solver_run_id = tr.id
            ORDER BY rm.iteration ASC NULLS LAST, rm.id ASC NULLS LAST;
            """,
            (requested_term_id, version_id, version_id),
        )
        rows = cur.fetchall()

    if not rows:
        return {"run_id": None, "run_code": "—", "objective_trace": []}

    run_id = int(rows[0]["run_id"])
    run_code = str(rows[0]["run_code"])
    trace: list[dict[str, Any]] = []
    for m in rows:
        if m.get("metric_id") is None:
            continue
        mdata = decrypt_row(cipher, "run_metrics", int(m["metric_id"]), m["encrypted_payload"])
        trace.append(
            {
                "iteration": int(m["iteration"]),
                "elapsed_seconds": float(m["elapsed_seconds"]),
                "best_obj": float(mdata.get("best_obj", 0.0)),
                "operator": str(mdata.get("operator", "")),
            }
        )

    return {
        "run_id": run_id,
        "run_code": run_code,
        "objective_trace": trace,
    }
