import hashlib
import json
from typing import Any

from app.core.exceptions import NotImplementedDomainError


class AuditService:
    """Immutable hash-chained audit logging service (PRD FR-AUTH-4, §12)."""

    @staticmethod
    def compute_state_hash(payload: dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()

    def record_event(self, **_kwargs: Any) -> None:
        raise NotImplementedDomainError("Audit event persistence")


class ImportExportService:
    """Untrusted workbook preview/commit and deterministic XLSX/CSV exports (PRD FR-07, §17)."""

    DANGEROUS_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

    @classmethod
    def sanitize_spreadsheet_cell(cls, value: str) -> str:
        """Prevent spreadsheet formula injection on export (PRD §17, §20)."""
        if value and value[0] in cls.DANGEROUS_FORMULA_PREFIXES:
            return f"'{value}"
        return value

    def preview_import(self, **_kwargs: Any) -> dict[str, Any]:
        raise NotImplementedDomainError("Workbook import preview")

    def commit_import(self, **_kwargs: Any) -> dict[str, Any]:
        raise NotImplementedDomainError("Atomic workbook import commit")

    def export_schedule_xlsx(self, **_kwargs: Any) -> bytes:
        raise NotImplementedDomainError("Deterministic XLSX schedule export")


class SolverOrchestratorService:
    """Enqueues durable solver runs, manages cancellation, and validates candidates (PRD §11)."""

    def submit_run(self, **_kwargs: Any) -> dict[str, Any]:
        raise NotImplementedDomainError("Durable solver run dispatch")

    def cancel_run(self, **_kwargs: Any) -> dict[str, Any]:
        raise NotImplementedDomainError("Solver run cancellation")
