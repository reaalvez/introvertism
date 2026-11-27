from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import Settings, get_settings
from app.core.exceptions import EncryptionError

ENVELOPE_PREFIX = "enc:v1"
NONCE_SIZE_BYTES = 12  # 96-bit NIST recommended nonce for AES-GCM
AES_256_KEY_SIZE_BYTES = 32  # 256-bit key


def decode_key_material(raw_key: str) -> bytes:
    """Decode a 32-byte key from hex (64 chars) or standard/url-safe base64."""
    cleaned = raw_key.strip()
    if len(cleaned) == 64:
        try:
            key = bytes.fromhex(cleaned)
            if len(key) == AES_256_KEY_SIZE_BYTES:
                return key
        except ValueError:
            pass

    padding = "=" * (-len(cleaned) % 4)
    try:
        key = base64.urlsafe_b64decode(cleaned + padding)
    except Exception as exc:
        raise EncryptionError("Invalid DATA_ENCRYPTION_KEY encoding; expected 32-byte base64url or hex.") from exc

    if len(key) != AES_256_KEY_SIZE_BYTES:
        raise EncryptionError(
            f"AES-256-GCM requires a {AES_256_KEY_SIZE_BYTES}-byte key, got {len(key)} bytes."
        )
    return key


def generate_key_b64() -> str:
    """Generate a cryptographically secure 256-bit key encoded as base64url."""
    return base64.urlsafe_b64encode(os.urandom(AES_256_KEY_SIZE_BYTES)).decode("ascii")


def _derive_subkey(master_key: bytes, info: bytes) -> bytes:
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=AES_256_KEY_SIZE_BYTES,
        salt=None,
        info=info,
    )
    return hkdf.derive(master_key)


@dataclass(frozen=True, slots=True)
class EncryptionContext:
    """Authenticated Associated Data (AAD) binding ciphertext to its storage location."""

    table: str
    column: str
    record_id: str | int | None = None

    def to_aad(self) -> bytes:
        rid = "" if self.record_id is None else str(self.record_id)
        return f"schedweave|{self.table}|{self.column}|{rid}".encode("utf-8")


class AES256GCMCipher:
    """Authenticated AES-256-GCM encryption and blind-indexing service.

    - Uses a fresh 96-bit CSPRNG nonce per encryption operation.
    - Derives independent data-encryption and blind-index keys via HKDF-SHA256.
    - Supports multi-key rotation (`active_key_id` + `keyring`) so older records
      can be decrypted and transparently re-encrypted without downtime.
    - Binds optional AAD (`EncryptionContext`) to prevent cross-row/column ciphertext swaps.
    """

    def __init__(self, active_key_id: str, master_keys: dict[str, bytes]) -> None:
        if active_key_id not in master_keys:
            raise EncryptionError(f"Active encryption key ID '{active_key_id}' is not present in keyring.")
        self._active_key_id = active_key_id
        self._aead_by_id: dict[str, AESGCM] = {}
        self._blind_index_keys: dict[str, bytes] = {}
        for key_id, raw_master in master_keys.items():
            if len(raw_master) != AES_256_KEY_SIZE_BYTES:
                raise EncryptionError(f"Key '{key_id}' must be exactly {AES_256_KEY_SIZE_BYTES} bytes.")
            enc_key = _derive_subkey(raw_master, f"schedweave:aes256gcm:data:{key_id}".encode("utf-8"))
            idx_key = _derive_subkey(raw_master, f"schedweave:hmac:blind-index:{key_id}".encode("utf-8"))
            self._aead_by_id[key_id] = AESGCM(enc_key)
            self._blind_index_keys[key_id] = idx_key

    @property
    def active_key_id(self) -> str:
        return self._active_key_id

    @staticmethod
    def _coerce_aad(context: EncryptionContext | bytes | str | None) -> bytes | None:
        if context is None:
            return None
        if isinstance(context, EncryptionContext):
            return context.to_aad()
        if isinstance(context, str):
            return context.encode("utf-8")
        return context

    def encrypt_bytes(
        self,
        plaintext: bytes,
        *,
        context: EncryptionContext | bytes | str | None = None,
    ) -> bytes:
        """Encrypt raw bytes into a self-describing binary envelope: `key_id_len|key_id|nonce|ct+tag`."""
        key_id_bytes = self._active_key_id.encode("utf-8")
        if len(key_id_bytes) > 255:
            raise EncryptionError("Encryption key ID exceeds 255 bytes.")
        nonce = os.urandom(NONCE_SIZE_BYTES)
        aad = self._coerce_aad(context)
        ciphertext = self._aead_by_id[self._active_key_id].encrypt(nonce, plaintext, aad)
        return bytes([len(key_id_bytes)]) + key_id_bytes + nonce + ciphertext

    def decrypt_bytes(
        self,
        blob: bytes,
        *,
        context: EncryptionContext | bytes | str | None = None,
    ) -> bytes:
        """Decrypt and verify a binary AES-256-GCM envelope produced by `encrypt_bytes`."""
        if len(blob) < 1 + NONCE_SIZE_BYTES + 16:
            raise EncryptionError("Encrypted payload is truncated or malformed.")
        key_id_len = blob[0]
        header_end = 1 + key_id_len
        nonce_end = header_end + NONCE_SIZE_BYTES
        if len(blob) < nonce_end + 16:
            raise EncryptionError("Encrypted payload header is malformed.")

        key_id = blob[1:header_end].decode("utf-8", errors="strict")
        aead = self._aead_by_id.get(key_id)
        if aead is None:
            raise EncryptionError(f"Unknown encryption key ID '{key_id}'.")

        nonce = blob[header_end:nonce_end]
        ciphertext = blob[nonce_end:]
        aad = self._coerce_aad(context)
        try:
            return aead.decrypt(nonce, ciphertext, aad)
        except InvalidTag as exc:
            raise EncryptionError("AES-256-GCM authentication failed (tampered payload or mismatched AAD).") from exc

    def encrypt_text(
        self,
        plaintext: str,
        *,
        context: EncryptionContext | bytes | str | None = None,
    ) -> str:
        """Encrypt UTF-8 text into a portable string envelope: `enc:v1:<key_id>:<b64url(nonce+ct+tag)>`."""
        nonce = os.urandom(NONCE_SIZE_BYTES)
        aad = self._coerce_aad(context)
        ciphertext = self._aead_by_id[self._active_key_id].encrypt(
            nonce,
            plaintext.encode("utf-8"),
            aad,
        )
        encoded = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
        return f"{ENVELOPE_PREFIX}:{self._active_key_id}:{encoded}"

    def decrypt_text(
        self,
        envelope: str,
        *,
        context: EncryptionContext | bytes | str | None = None,
    ) -> str:
        """Decrypt and authenticate a string envelope produced by `encrypt_text`."""
        parts = envelope.split(":", 3)
        if len(parts) != 4 or f"{parts[0]}:{parts[1]}" != ENVELOPE_PREFIX:
            raise EncryptionError("Invalid encrypted text envelope format.")
        _, _, key_id, encoded = parts
        aead = self._aead_by_id.get(key_id)
        if aead is None:
            raise EncryptionError(f"Unknown encryption key ID '{key_id}'.")

        raw = base64.urlsafe_b64decode(encoded.encode("ascii"))
        if len(raw) < NONCE_SIZE_BYTES + 16:
            raise EncryptionError("Encrypted text envelope is truncated.")
        nonce, ciphertext = raw[:NONCE_SIZE_BYTES], raw[NONCE_SIZE_BYTES:]
        aad = self._coerce_aad(context)
        try:
            plaintext = aead.decrypt(nonce, ciphertext, aad)
        except InvalidTag as exc:
            raise EncryptionError("AES-256-GCM authentication failed (tampered payload or mismatched AAD).") from exc
        return plaintext.decode("utf-8")

    def encrypt_json(
        self,
        payload: Any,
        *,
        context: EncryptionContext | bytes | str | None = None,
    ) -> bytes:
        """Serialize a JSON-compatible object deterministically and encrypt it as BYTEA."""
        serialized = json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")
        return self.encrypt_bytes(serialized, context=context)

    def decrypt_json(
        self,
        blob: bytes,
        *,
        context: EncryptionContext | bytes | str | None = None,
    ) -> Any:
        """Decrypt and deserialize a JSON payload encrypted with `encrypt_json`."""
        plaintext = self.decrypt_bytes(blob, context=context)
        return json.loads(plaintext.decode("utf-8"))

    def blind_index(self, value: str, *, purpose: str, normalize_case: bool = True) -> str:
        """Compute a keyed HMAC-SHA256 blind index for exact-match lookups on encrypted fields."""
        normalized = value.strip().lower() if normalize_case else value.strip()
        key = self._blind_index_keys[self._active_key_id]
        mac = hmac.new(key, f"{purpose}|{normalized}".encode("utf-8"), hashlib.sha256).hexdigest()
        return f"{self._active_key_id}:{mac}"


@lru_cache
def get_cipher() -> AES256GCMCipher:
    return build_cipher(get_settings())


def build_cipher(settings: Settings) -> AES256GCMCipher:
    master_keys: dict[str, bytes] = {
        settings.data_encryption_key_id: decode_key_material(settings.data_encryption_key),
    }
    for key_id, raw_key in settings.parsed_keyring().items():
        master_keys[key_id] = decode_key_material(raw_key)
    return AES256GCMCipher(
        active_key_id=settings.data_encryption_key_id,
        master_keys=master_keys,
    )
