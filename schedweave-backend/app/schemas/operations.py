from typing import Literal

from pydantic import BaseModel, Field


class ImportPreviewResponse(BaseModel):
    batch_id: int
    filename: str
    file_sha256: str
    total_rows: int
    valid_rows: int
    error_rows: int
    row_errors: list[dict[str, object]] = Field(default_factory=list)


class ImportCommitRequest(BaseModel):
    batch_id: int
    idempotency_key: str


class ExportArtifactRead(BaseModel):
    schedule_version_id: int
    export_format: Literal["xlsx", "csv", "pdf", "ics"]
    content_sha256: str
    download_url: str


class AuditEventRead(BaseModel):
    id: int
    action: str
    resource_type: str
    resource_id: str
    outcome: Literal["Success", "Denied", "Failed"]
    actor_name: str
    actor_initials: str
    category: str
    description: str
    old_hash: str | None = None
    new_hash: str | None = None
    created_at: str
