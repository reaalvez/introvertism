from statistics import mean
from typing import Any

from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.services.db_helpers import (
    DAY_NAMES,
    TIME_SLOTS,
    decrypt_row,
    get_active_term_id,
    get_latest_version_row,
    slot_from_time,
)

router = APIRouter(prefix="/analytics", tags=["Analytics & Visualizations"])


def _resolve_version(cur: Any, term_id: int, version_id: int | None) -> dict[str, Any] | None:
    if version_id is not None:
        cur.execute(
            """
            SELECT id, term_id, solver_run_id, state, revision, is_hard_validated, encrypted_payload
            FROM schedule_versions
            WHERE id = %s;
            """,
            (version_id,),
        )
        row = cur.fetchone()
        if row:
            return row
    return get_latest_version_row(cur, term_id)


def _compute_faculty_loads(
    cur: Any,
    cipher: CipherDep,
    version_id: int | None,
) -> list[dict[str, Any]]:
    cur.execute("SELECT id, encrypted_payload FROM courses;")
    courses = {
        int(r["id"]): decrypt_row(cipher, "courses", int(r["id"]), r["encrypted_payload"])
        for r in cur.fetchall()
    }
    cur.execute("SELECT id, encrypted_payload FROM faculty ORDER BY id ASC;")
    faculty_rows = cur.fetchall()

    loads: dict[int, float] = {}
    if version_id is not None:
        cur.execute(
            """
            SELECT DISTINCT se.faculty_id, se.offering_id, o.course_id
            FROM schedule_events se
            LEFT JOIN offerings o ON o.id = se.offering_id
            WHERE se.version_id = %s AND se.is_unassigned = FALSE AND se.faculty_id IS NOT NULL;
            """,
            (version_id,),
        )
        for ev in cur.fetchall():
            fid = int(ev["faculty_id"])
            cid = int(ev["course_id"]) if ev.get("course_id") is not None else None
            units = float(courses.get(cid, {}).get("units", 3.0)) if cid else 3.0
            loads[fid] = loads.get(fid, 0.0) + units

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
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        ver = _resolve_version(cur, term_id, version_id)
        vid = int(ver["id"]) if ver else None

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

        cur.execute("SELECT COUNT(*) AS cnt FROM offerings WHERE term_id = %s;", (term_id,))
        total_offerings = int(cur.fetchone()["cnt"])

        placed = 0
        unassigned = 0
        day_counts: dict[int, int] = {d: 0 for d in range(5)}
        if vid is not None:
            cur.execute(
                "SELECT day_index, is_unassigned FROM schedule_events WHERE version_id = %s;",
                (vid,),
            )
            for ev in cur.fetchall():
                if ev["is_unassigned"]:
                    unassigned += 1
                else:
                    placed += 1
                    d = int(ev["day_index"] or 0)
                    if d in day_counts:
                        day_counts[d] += 1

        cur.execute("SELECT COUNT(*) AS cnt FROM rooms WHERE is_active = TRUE;")
        active_rooms = max(1, int(cur.fetchone()["cnt"]))

        faculty_loads = _compute_faculty_loads(cur, cipher, vid)
        unit_vals = [f["units"] for f in faculty_loads] or [0.0]
        mean_load = round(mean(unit_vals), 1)
        mad_units = round(mean([abs(u - mean_load) for u in unit_vals]), 1)

        soft_penalty = 0.0
        run_code = "—"
        if ver and ver.get("solver_run_id"):
            rid = int(ver["solver_run_id"])
            cur.execute("SELECT id, run_code, encrypted_payload FROM solver_runs WHERE id = %s;", (rid,))
            run_row = cur.fetchone()
            if run_row:
                run_code = str(run_row["run_code"])
                rdata = decrypt_row(cipher, "solver_runs", rid, run_row["encrypted_payload"])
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
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        ver = _resolve_version(cur, term_id, version_id)
        vid = int(ver["id"]) if ver else None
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
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        ver = _resolve_version(cur, term_id, version_id)
        vid = int(ver["id"]) if ver else None

        cur.execute("SELECT COUNT(*) AS cnt FROM rooms WHERE is_active = TRUE;")
        active_rooms = max(1, int(cur.fetchone()["cnt"]))

        occupied: dict[tuple[int, int], int] = {}
        if vid is not None:
            cur.execute(
                """
                SELECT day_index, start_slot
                FROM schedule_events
                WHERE version_id = %s AND is_unassigned = FALSE AND day_index IS NOT NULL;
                """,
                (vid,),
            )
            for row in cur.fetchall():
                key = (int(row["day_index"]), int(row["start_slot"] or 0))
                occupied[key] = occupied.get(key, 0) + 1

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
    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        ver = _resolve_version(cur, term_id, version_id)
        run_id = int(ver["solver_run_id"]) if ver and ver.get("solver_run_id") else None
        if run_id is None:
            cur.execute(
                "SELECT id FROM solver_runs WHERE term_id = %s ORDER BY created_at DESC, id DESC LIMIT 1;",
                (term_id,),
            )
            r = cur.fetchone()
            run_id = int(r["id"]) if r else None

        trace: list[dict[str, Any]] = []
        run_code = "—"
        if run_id is not None:
            cur.execute("SELECT run_code FROM solver_runs WHERE id = %s;", (run_id,))
            rr = cur.fetchone()
            run_code = str(rr["run_code"]) if rr else "—"
            cur.execute(
                """
                SELECT id, iteration, elapsed_seconds, encrypted_payload
                FROM run_metrics
                WHERE solver_run_id = %s
                ORDER BY iteration ASC, id ASC;
                """,
                (run_id,),
            )
            for m in cur.fetchall():
                mdata = decrypt_row(cipher, "run_metrics", int(m["id"]), m["encrypted_payload"])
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
