import hashlib
import io

from fastapi import APIRouter
from fastapi.responses import Response
import openpyxl
from openpyxl.styles import Font, PatternFill

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.operations import ExportArtifactRead
from app.services.db_helpers import DAY_NAMES, decrypt_row, encrypt_row, next_id
from app.services.orchestration import ImportExportService

router = APIRouter(prefix="/exports", tags=["Exports"])

SCHEDULE_HEADERS = [
    "Course Code",
    "Title",
    "Section",
    "Faculty",
    "Room",
    "Day",
    "Start Time",
    "End Time",
    "Pinned",
]


def _fetch_schedule_export_rows(version_id: int, conn: DbDep, cipher: CipherDep) -> list[list[object]]:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM schedule_versions WHERE id = %s;", (version_id,))
        if cur.fetchone() is None:
            raise NotFoundError(f"Schedule version {version_id} not found.")
        cur.execute(
            """
            SELECT id, day_index, is_pinned, is_unassigned, encrypted_payload
            FROM schedule_events
            WHERE version_id = %s
            ORDER BY day_index ASC, start_slot ASC, id ASC;
            """,
            (version_id,),
        )
        rows = cur.fetchall()

    export_rows: list[list[object]] = []
    for row in rows:
        data = decrypt_row(cipher, "schedule_events", int(row["id"]), row["encrypted_payload"])
        day_name = DAY_NAMES[int(row["day_index"]) % 7] if row.get("day_index") is not None else "TBA"
        export_rows.append(
            [
                data.get("course_code", ""),
                data.get("title", ""),
                data.get("section", ""),
                data.get("faculty_name", "Unassigned"),
                data.get("room_code", "TBA"),
                day_name,
                data.get("start_time", ""),
                data.get("end_time", ""),
                "Yes" if row["is_pinned"] else "No",
            ]
        )
    return export_rows


def _build_schedule_csv(version_id: int, conn: DbDep, cipher: CipherDep) -> bytes:
    rows = _fetch_schedule_export_rows(version_id, conn, cipher)
    return ImportExportService.build_csv_bytes(SCHEDULE_HEADERS, rows)


def _build_schedule_xlsx(version_id: int, conn: DbDep, cipher: CipherDep) -> bytes:
    rows = _fetch_schedule_export_rows(version_id, conn, cipher)
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = f"Schedule v{version_id}"

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")

    ws.append([ImportExportService.sanitize_spreadsheet_cell(h) for h in SCHEDULE_HEADERS])
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    for r in rows:
        ws.append([ImportExportService.sanitize_spreadsheet_cell(str(v)) for v in r])

    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(40, max(12, max_len + 3))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/{version_id}.xlsx", response_model=ExportArtifactRead, summary="Generate deterministic official Excel workbook export artifact (PRD §13)")
def export_schedule_xlsx(
    version_id: int,
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> ExportArtifactRead:
    content = _build_schedule_xlsx(version_id, conn, cipher)
    digest = hashlib.sha256(content).hexdigest()
    with conn.cursor() as cur:
        ea_id = next_id(cur, "export_artifacts")
        key_id, blob = encrypt_row(
            cipher,
            "export_artifacts",
            ea_id,
            {"filename": f"schedweave-schedule-v{version_id}.xlsx", "size_bytes": len(content)},
        )
        cur.execute(
            """
            INSERT INTO export_artifacts (
                id, schedule_version_id, export_format, content_sha256,
                requested_by, expires_at, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, 'xlsx', %s, %s, NOW() + INTERVAL '24 hours', %s, %s);
            """,
            (ea_id, version_id, digest, principal.user_id, key_id, blob),
        )
    return ExportArtifactRead(
        schedule_version_id=version_id,
        export_format="xlsx",
        content_sha256=digest,
        download_url=f"/api/v1/exports/{version_id}/download.xlsx",
    )


@router.get("/{version_id}/download.xlsx", summary="Download official Excel (.xlsx) workbook for a schedule version")
def download_schedule_xlsx(
    version_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> Response:
    content = _build_schedule_xlsx(version_id, conn, cipher)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="schedweave-v{version_id}.xlsx"'},
    )


@router.get("/{version_id}/download.csv", summary="Download sanitized CSV for a schedule version")
def download_schedule_csv(
    version_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> Response:
    content = _build_schedule_csv(version_id, conn, cipher)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="schedweave-v{version_id}.csv"'},
    )


def _build_experiment_csv(experiment_id: int, conn: DbDep, cipher: CipherDep) -> bytes:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM experiments WHERE id = %s;", (experiment_id,))
        if cur.fetchone() is None:
            raise NotFoundError(f"Experiment {experiment_id} not found.")
        cur.execute(
            """
            SELECT id, algorithm, paired_seed, is_feasible, hard_conflicts, encrypted_payload
            FROM benchmark_results
            WHERE experiment_id = %s
            ORDER BY algorithm ASC, paired_seed ASC;
            """,
            (experiment_id,),
        )
        rows = cur.fetchall()

    csv_rows: list[list[object]] = []
    for row in rows:
        data = decrypt_row(cipher, "benchmark_results", int(row["id"]), row["encrypted_payload"])
        csv_rows.append(
            [
                experiment_id,
                row["algorithm"],
                row["paired_seed"],
                "Feasible" if row["is_feasible"] else "Infeasible",
                row["hard_conflicts"],
                data.get("total_penalty", 0.0),
                data.get("runtime_seconds", 0.0),
                data.get("peak_ram_mb", 0),
                data.get("unassigned_count", 0),
            ]
        )

    return ImportExportService.build_csv_bytes(
        ["Experiment ID", "Algorithm", "Seed", "Feasibility", "Hard Conflicts", "Total Penalty", "Runtime (s)", "Peak RAM (MB)", "Unassigned"],
        csv_rows,
    )


@router.get("/experiments/{experiment_id}.csv", response_model=ExportArtifactRead, summary="Export benchmark experiment results metadata as CSV")
def export_experiment_csv(
    experiment_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> ExportArtifactRead:
    content = _build_experiment_csv(experiment_id, conn, cipher)
    digest = hashlib.sha256(content).hexdigest()
    return ExportArtifactRead(
        schedule_version_id=experiment_id,
        export_format="csv",
        content_sha256=digest,
        download_url=f"/api/v1/exports/experiments/{experiment_id}/download.csv",
    )


@router.get("/experiments/{experiment_id}/download.csv", summary="Download benchmark experiment results CSV")
def download_experiment_csv(
    experiment_id: int,
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> Response:
    content = _build_experiment_csv(experiment_id, conn, cipher)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="schedweave-experiment-{experiment_id}.csv"'},
    )
