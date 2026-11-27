from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep
from app.core.crypto import EncryptionContext
from app.core.exceptions import NotFoundError, NotImplementedDomainError
from app.schemas.academic import TermCreate, TermRead
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/terms", tags=["Academic Terms"])


def _row_to_term_read(row: dict, cipher: CipherDep) -> TermRead:
    term_id = int(row["id"])
    data = cipher.decrypt_json(
        bytes(row["encrypted_payload"]),
        context=EncryptionContext(table="terms", column="encrypted_payload", record_id=term_id),
    )
    return TermRead(
        id=term_id,
        code=str(data["code"]),
        label=str(data["label"]),
        semester=str(data["semester"]),
        timezone=str(row["timezone"]),
        start_date=data.get("start_date"),
        end_date=data.get("end_date"),
        slot_granularity_minutes=int(data.get("slot_granularity_minutes", 30)),
        is_active=bool(row["is_active"]),
        is_archived=bool(row["is_archived"]),
        official_version_id=row.get("official_version_id"),
        revision=int(row["revision"]),
    )


@router.get("", response_model=list[TermRead], summary="List decrypted academic terms")
def list_terms(_principal: CurrentPrincipalDep, conn: DbDep, cipher: CipherDep) -> list[TermRead]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, timezone, is_active, is_archived, official_version_id, revision, encrypted_payload
            FROM terms
            ORDER BY is_active DESC, id ASC;
            """
        )
        rows = cur.fetchall()
    return [_row_to_term_read(row, cipher) for row in rows]


@router.post("", response_model=TermRead, summary="Create academic term and slot grid")
def create_term(payload: TermCreate) -> TermRead:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/terms")


@router.get("/{term_id}", response_model=TermRead, summary="Fetch term configuration")
def get_term(term_id: int, _principal: CurrentPrincipalDep, conn: DbDep, cipher: CipherDep) -> TermRead:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, timezone, is_active, is_archived, official_version_id, revision, encrypted_payload
            FROM terms
            WHERE id = %s;
            """,
            (term_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise NotFoundError(f"Academic term {term_id} not found.")
    return _row_to_term_read(row, cipher)


@router.get("/{term_id}/instances", response_model=MessageResponse, summary="List frozen input snapshots (PRD §13)")
def list_term_instances(term_id: int) -> MessageResponse:
    _ = term_id
    raise NotImplementedDomainError("GET /api/v1/terms/{term_id}/instances")


@router.post("/{term_id}/instances", response_model=MessageResponse, summary="Freeze canonical encrypted InstanceDTO snapshot")
def freeze_term_instance(term_id: int) -> MessageResponse:
    _ = term_id
    raise NotImplementedDomainError("POST /api/v1/terms/{term_id}/instances")
