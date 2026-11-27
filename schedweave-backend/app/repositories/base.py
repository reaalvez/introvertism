from typing import Any

import psycopg

from app.core.crypto import AES256GCMCipher, EncryptionContext, get_cipher


class EncryptedRepository:
    """Base psycopg 3 repository enforcing AES-256-GCM encryption for all domain payloads.

    Subclasses define `table_name` and delegate serialization/encryption through
    `encrypt_payload` / `decrypt_payload` with table+column+record AAD binding.
    """

    table_name: str = ""

    def __init__(
        self,
        conn: psycopg.Connection[dict[str, Any]],
        cipher: AES256GCMCipher | None = None,
    ) -> None:
        self.conn = conn
        self.cipher = cipher or get_cipher()

    def _context(self, column: str = "encrypted_payload", record_id: str | int | None = None) -> EncryptionContext:
        return EncryptionContext(table=self.table_name, column=column, record_id=record_id)

    def encrypt_payload(
        self,
        payload: dict[str, Any],
        *,
        column: str = "encrypted_payload",
        record_id: str | int | None = None,
    ) -> tuple[str, bytes]:
        """Encrypt a domain payload dict and return `(encryption_key_id, ciphertext_bytes)`."""
        ciphertext = self.cipher.encrypt_json(
            payload,
            context=self._context(column=column, record_id=record_id),
        )
        return self.cipher.active_key_id, ciphertext

    def decrypt_payload(
        self,
        blob: bytes | memoryview,
        *,
        column: str = "encrypted_payload",
        record_id: str | int | None = None,
    ) -> dict[str, Any]:
        """Decrypt and authenticate a BYTEA payload fetched from PostgreSQL."""
        raw = bytes(blob) if isinstance(blob, memoryview) else blob
        data = self.cipher.decrypt_json(
            raw,
            context=self._context(column=column, record_id=record_id),
        )
        return dict(data)

    def blind_index(self, value: str, *, field: str, normalize_case: bool = True) -> str:
        """Compute deterministic HMAC-SHA256 blind index scoped to `table.field`."""
        return self.cipher.blind_index(
            value,
            purpose=f"{self.table_name}.{field}",
            normalize_case=normalize_case,
        )
