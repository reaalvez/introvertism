"""Audit, import/export, and solver orchestration services."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from typing import Any

import psycopg

from app.core.crypto import AES256GCMCipher
from app.core.security import AuthenticatedPrincipal
from app.services.db_helpers import record_audit_event


class AuditService:
    """Immutable hash-chained audit logging service (PRD FR-AUTH-4, §12)."""

    @staticmethod
    def compute_state_hash(payload: dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()

    def record_event(
        self,
        cur: psycopg.Cursor[dict[str, Any]],
        cipher: AES256GCMCipher,
        principal: AuthenticatedPrincipal | None,
        *,
        term_id: int | None,
        action: str,
        resource_type: str,
        resource_id: str | int,
        category: str,
        description: str,
        outcome: str = "Success",
    ) -> int:
        return record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            category=category,
            description=description,
            outcome=outcome,
        )


class ImportExportService:
    """Untrusted workbook preview/commit and deterministic CSV/XLSX exports (PRD FR-07, §17)."""

    DANGEROUS_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

    @classmethod
    def sanitize_spreadsheet_cell(cls, value: str) -> str:
        """Prevent spreadsheet formula injection on export (PRD §17, §20)."""
        if value and value[0] in cls.DANGEROUS_FORMULA_PREFIXES:
            return f"'{value}"
        return value

    @classmethod
    def build_csv_bytes(cls, headers: list[str], rows: list[list[Any]]) -> bytes:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([cls.sanitize_spreadsheet_cell(str(h)) for h in headers])
        for row in rows:
            writer.writerow([cls.sanitize_spreadsheet_cell(str(v)) for v in row])
        return buf.getvalue().encode("utf-8")
