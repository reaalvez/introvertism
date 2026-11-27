import csv
import hashlib
import io

from fastapi import APIRouter, File, UploadFile

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.operations import ImportCommitRequest, ImportPreviewResponse
from app.services.db_helpers import (
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    next_id,
    record_audit_event,
)

router = APIRouter(prefix="/imports", tags=["Workbook Imports"])


@router.post("/preview", response_model=ImportPreviewResponse, summary="Dry-run Excel/CSV mapping and validation (PRD §13)")
async def preview_import(
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    file: UploadFile = File(...),
) -> ImportPreviewResponse:
    raw_bytes = await file.read()
    file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    filename = file.filename or "upload.csv"

    text = raw_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    valid_records: list[dict[str, object]] = []
    row_errors: list[dict[str, object]] = []

    total_rows = 0
    for idx, row in enumerate(reader, start=2):
        total_rows += 1
        code = (row.get("code") or row.get("Code") or row.get("course_code") or "").strip()
        title = (row.get("title") or row.get("Title") or row.get("name") or "").strip()
        if not code or not title:
            row_errors.append({"row": idx, "error": "Missing required 'code' or 'title' column."})
            continue
        try:
            units = float(row.get("units") or row.get("Units") or 3.0)
            lec = float(row.get("lecture_hours") or row.get("lecture") or 2.0)
            lab = float(row.get("lab_hours") or row.get("lab") or 0.0)
        except ValueError:
            row_errors.append({"row": idx, "error": "Numeric fields (units, lecture_hours, lab_hours) must be numbers."})
            continue
        room_type = (row.get("required_room_type") or row.get("room_type") or "Lecture Room").strip()
        valid_records.append(
            {
                "code": code,
                "title": title,
                "units": units,
                "lecture_hours": lec,
                "lab_hours": lab,
                "required_room_type": room_type,
            }
        )

    with conn.cursor() as cur:
        term_id = get_active_term_id(cur)
        bid = next_id(cur, "import_batches")
        key_id, blob = encrypt_row(
            cipher,
            "import_batches",
            bid,
            {
                "filename": filename,
                "valid_records": valid_records,
                "validation_errors": row_errors,
                "row_counts": {"total": total_rows, "valid": len(valid_records), "errors": len(row_errors)},
            },
        )
        cur.execute(
            """
            INSERT INTO import_batches (
                id, term_id, status, uploaded_by, file_sha256, encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, 'Previewed', %s, %s, %s, %s);
            """,
            (bid, term_id, principal.user_id, file_sha256, key_id, blob),
        )

    return ImportPreviewResponse(
        batch_id=bid,
        filename=filename,
        file_sha256=file_sha256,
        total_rows=total_rows,
        valid_rows=len(valid_records),
        error_rows=len(row_errors),
        row_errors=row_errors,
    )


@router.post("/commit", response_model=MessageResponse, summary="Atomically commit validated import batch (PRD §13)")
def commit_import(
    payload: ImportCommitRequest,
    principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, term_id, status, encrypted_payload FROM import_batches WHERE id = %s;",
            (payload.batch_id,),
        )
        batch = cur.fetchone()
        if batch is None:
            raise NotFoundError(f"Import batch {payload.batch_id} not found.")
        if batch["status"] == "Committed":
            return MessageResponse(message="Import batch already committed.", scaffold=False)

        data = decrypt_row(cipher, "import_batches", payload.batch_id, batch["encrypted_payload"])
        valid_records = list(data.get("valid_records", []))
        inserted = 0

        for rec in valid_records:
            code = str(rec["code"])
            code_idx = cipher.blind_index(code, purpose="courses.code")
            cur.execute("SELECT id FROM courses WHERE code_blind_idx = %s;", (code_idx,))
            if cur.fetchone():
                continue
            cid = next_id(cur, "courses")
            key_id, blob = encrypt_row(cipher, "courses", cid, dict(rec))
            cur.execute(
                """
                INSERT INTO courses (id, code_blind_idx, encryption_key_id, encrypted_payload)
                VALUES (%s, %s, %s, %s);
                """,
                (cid, code_idx, key_id, blob),
            )
            inserted += 1

        cur.execute(
            """
            UPDATE import_batches
            SET status = 'Committed', idempotency_key = %s, committed_at = NOW()
            WHERE id = %s;
            """,
            (payload.idempotency_key, payload.batch_id),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=int(batch["term_id"]),
            action="COMMIT_IMPORT",
            resource_type="import_batch",
            resource_id=payload.batch_id,
            category="Catalog",
            description=f"Committed CSV import '{data.get('filename', 'upload.csv')}' ({inserted} new courses)",
        )

    return MessageResponse(
        message=f"Committed {inserted} new course record(s) from batch #{payload.batch_id}.",
        scaffold=False,
    )
