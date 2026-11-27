"""Shared AES-256-GCM database helpers, time-slot utilities, and audit chain writer."""

from __future__ import annotations

from contextvars import ContextVar
import hashlib
import json
from typing import Any

import psycopg

from app.core.crypto import AES256GCMCipher, EncryptionContext
from app.core.exceptions import NotFoundError
from app.core.security import AuthenticatedPrincipal

REQUEST_TERM_ID: ContextVar[int | None] = ContextVar("request_term_id", default=None)

DAY_NAMES: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

TIME_SLOTS: tuple[str, ...] = (
    "08:00",
    "09:00",
    "10:00",
    "11:00",
    "13:00",
    "14:00",
    "15:00",
    "16:00",
)

TIME_TO_HALF_HOUR_SLOT: dict[str, int] = {
    "08:00": 0,
    "08:30": 1,
    "09:00": 2,
    "09:30": 3,
    "10:00": 4,
    "10:30": 5,
    "11:00": 6,
    "11:30": 7,
    "12:00": 8,
    "12:30": 9,
    "13:00": 10,
    "13:30": 11,
    "14:00": 12,
    "14:30": 13,
    "15:00": 14,
    "15:30": 15,
    "16:00": 16,
    "16:30": 17,
    "17:00": 18,
}

HALF_HOUR_SLOT_TO_TIME: dict[int, str] = {v: k for k, v in TIME_TO_HALF_HOUR_SLOT.items()}


def slot_from_time(start_time: str) -> int:
    if start_time in TIME_TO_HALF_HOUR_SLOT:
        return TIME_TO_HALF_HOUR_SLOT[start_time]
    try:
        hours, mins = [int(p) for p in start_time.split(":")[:2]]
        return max(0, (hours - 8) * 2 + (1 if mins >= 30 else 0))
    except Exception:
        return 0


def time_from_slot(slot: int) -> str:
    if slot in HALF_HOUR_SLOT_TO_TIME:
        return HALF_HOUR_SLOT_TO_TIME[slot]
    total_mins = 8 * 60 + slot * 30
    return f"{(total_mins // 60):02d}:{(total_mins % 60):02d}"


def end_time_from_start(start_time: str, duration_slots: int = 3) -> str:
    return time_from_slot(slot_from_time(start_time) + max(1, duration_slots))


def sha256_json(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def next_id(cur: psycopg.Cursor[dict[str, Any]], table: str) -> int:
    cur.execute("SELECT nextval(pg_get_serial_sequence(%s, 'id')) AS id;", (table,))
    row = cur.fetchone()
    assert row is not None
    return int(row["id"])


def encrypt_row(
    cipher: AES256GCMCipher,
    table: str,
    record_id: int,
    payload: dict[str, Any],
) -> tuple[str, bytes]:
    ctx = EncryptionContext(table=table, column="encrypted_payload", record_id=record_id)
    return cipher.active_key_id, cipher.encrypt_json(payload, context=ctx)


def decrypt_row(
    cipher: AES256GCMCipher,
    table: str,
    record_id: int,
    blob: bytes | memoryview,
) -> dict[str, Any]:
    raw = bytes(blob) if isinstance(blob, memoryview) else blob
    ctx = EncryptionContext(table=table, column="encrypted_payload", record_id=record_id)
    return dict(cipher.decrypt_json(raw, context=ctx))


def get_active_term_row(
    cur: psycopg.Cursor[dict[str, Any]],
    term_id: int | None = None,
) -> dict[str, Any]:
    requested_id = term_id if term_id is not None else REQUEST_TERM_ID.get()
    if requested_id is not None:
        cur.execute(
            """
            SELECT id, timezone, is_active, is_archived, official_version_id, revision, encrypted_payload
            FROM terms
            WHERE id = %s;
            """,
            (requested_id,),
        )
        requested_row = cur.fetchone()
        if requested_row is not None:
            return requested_row

    cur.execute(
        """
        SELECT id, timezone, is_active, is_archived, official_version_id, revision, encrypted_payload
        FROM terms
        ORDER BY is_active DESC, id ASC
        LIMIT 1;
        """
    )
    row = cur.fetchone()
    if row is None:
        raise NotFoundError("No academic terms found in database.")
    return row


def get_active_term_id(
    cur: psycopg.Cursor[dict[str, Any]],
    term_id: int | None = None,
) -> int:
    return int(get_active_term_row(cur, term_id=term_id)["id"])


def get_latest_version_row(
    cur: psycopg.Cursor[dict[str, Any]],
    term_id: int,
    *,
    state: str | None = None,
) -> dict[str, Any] | None:
    if state:
        cur.execute(
            """
            SELECT id, term_id, parent_version_id, solver_run_id, state, revision,
                   is_hard_validated, published_at, encrypted_payload, created_at, updated_at
            FROM schedule_versions
            WHERE term_id = %s AND state = %s
            ORDER BY updated_at DESC, id DESC
            LIMIT 1;
            """,
            (term_id, state),
        )
    else:
        cur.execute(
            """
            SELECT id, term_id, parent_version_id, solver_run_id, state, revision,
                   is_hard_validated, published_at, encrypted_payload, created_at, updated_at
            FROM schedule_versions
            WHERE term_id = %s
            ORDER BY
                CASE WHEN state = 'Draft' THEN 0 WHEN state = 'InReview' THEN 1 WHEN state = 'Approved' THEN 2 ELSE 3 END,
                updated_at DESC,
                id DESC
            LIMIT 1;
            """,
            (term_id,),
        )
    return cur.fetchone()


def record_audit_event(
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
    """Append an encrypted hash-chained row into `audit_events`."""
    cur.execute("SELECT new_hash FROM audit_events ORDER BY id DESC LIMIT 1;")
    prev = cur.fetchone()
    prev_hash = str(prev["new_hash"]) if prev and prev.get("new_hash") else ("0" * 64)

    actor_name = principal.display_name if principal else "SchedWeave"
    actor_initials = principal.avatar if principal else "SW"
    actor_user_id = principal.user_id if principal else None

    payload = {
        "actor_name": actor_name,
        "actor_initials": actor_initials,
        "category": category,
        "description": description,
    }
    new_hash = sha256_json(
        {
            "prev": prev_hash,
            "action": action,
            "resource_type": resource_type,
            "resource_id": str(resource_id),
            "payload": payload,
        }
    )
    aid = next_id(cur, "audit_events")
    key_id, blob = encrypt_row(cipher, "audit_events", aid, payload)
    cur.execute(
        """
        INSERT INTO audit_events (
            id, term_id, actor_user_id, action, resource_type, resource_id,
            outcome, old_hash, new_hash, encryption_key_id, encrypted_payload
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """,
        (
            aid,
            term_id,
            actor_user_id,
            action,
            resource_type,
            str(resource_id),
            outcome,
            prev_hash,
            new_hash,
            key_id,
            blob,
        ),
    )
    return aid
