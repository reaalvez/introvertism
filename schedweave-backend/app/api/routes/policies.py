from fastapi import APIRouter

from app.api.deps import AdminOnlyDep, AdminOrCoordinatorDep, CipherDep, CurrentPrincipalDep, DbDep
from app.core.exceptions import ConflictError, NotFoundError
from app.schemas.common import MessageResponse
from app.schemas.resources import PolicyCreate, PolicyRead, PolicyRuleSchema
from app.services.db_helpers import (
    REQUEST_TERM_ID,
    decrypt_row,
    encrypt_row,
    get_active_term_id,
    next_id,
    record_audit_event,
    sha256_json,
)

router = APIRouter(prefix="/policies", tags=["Constraints & Policies"])


def _build_policy_read(row: dict, rules: list[PolicyRuleSchema], cipher: CipherDep) -> PolicyRead:
    pid = int(row["id"])
    data = decrypt_row(cipher, "policies", pid, row["encrypted_payload"])
    return PolicyRead(
        id=pid,
        term_id=int(row["term_id"]),
        version_tag=str(row["version_tag"]),
        description=data.get("description"),
        preset_name=str(data.get("preset_name", "Balanced Campus Default")),
        rules=rules,
        policy_hash=str(row["policy_hash"]),
        status=row["status"],
        effective_date=row["effective_date"].isoformat() if row.get("effective_date") else None,
        approved_at=row["approved_at"].isoformat() if row.get("approved_at") else None,
        approval_notes=data.get("approval_notes"),
    )


def _load_policy_read(cur: object, row: dict, cipher: CipherDep) -> PolicyRead:
    pid = int(row["id"])
    cur.execute(  # type: ignore[attr-defined]
        """
        SELECT id, rule_key, severity, is_relaxable, is_enabled, weight, encrypted_payload
        FROM policy_rules
        WHERE policy_version_id = %s
        ORDER BY severity ASC, rule_key ASC;
        """,
        (pid,),
    )
    rules: list[PolicyRuleSchema] = []
    for r in cur.fetchall():  # type: ignore[attr-defined]
        rid = int(r["id"])
        rdata = decrypt_row(cipher, "policy_rules", rid, r["encrypted_payload"])
        rules.append(
            PolicyRuleSchema(
                rule_key=str(r["rule_key"]),
                human_name=str(rdata.get("human_name", r["rule_key"])),
                severity=r["severity"],
                scope=str(rdata.get("scope", "All offerings")),
                detail=str(rdata.get("detail", "")),
                is_relaxable=bool(r["is_relaxable"]),
                is_enabled=bool(r["is_enabled"]),
                weight=int(r["weight"]) if r.get("weight") is not None else None,
            )
        )
    return _build_policy_read(row, rules, cipher)


@router.get("", response_model=list[PolicyRead], summary="List policy versions with decrypted rules")
def list_policies(
    _principal: CurrentPrincipalDep,
    conn: DbDep,
    cipher: CipherDep,
    term_id: int | None = None,
) -> list[PolicyRead]:
    requested_term_id = term_id if term_id is not None else REQUEST_TERM_ID.get()
    with conn.cursor() as cur:
        if term_id is not None:
            cur.execute(
                """
                SELECT
                    p.id, p.term_id, p.version_tag, p.policy_hash, p.status,
                    p.effective_date, p.approved_at, p.encrypted_payload,
                    pr.id AS rule_id, pr.rule_key, pr.severity, pr.is_relaxable,
                    pr.is_enabled, pr.weight, pr.encrypted_payload AS rule_payload
                FROM policies p
                LEFT JOIN policy_rules pr ON pr.policy_version_id = p.id
                WHERE p.term_id = %s
                ORDER BY
                    CASE WHEN p.status = 'Approved' THEN 0 WHEN p.status = 'Draft' THEN 1 ELSE 2 END,
                    p.id DESC,
                    pr.severity ASC,
                    pr.rule_key ASC;
                """,
                (term_id,),
            )
        else:
            cur.execute(
                """
                WITH active_term AS (
                    SELECT id
                    FROM terms
                    ORDER BY COALESCE(id = %s, FALSE) DESC, is_active DESC, id ASC
                    LIMIT 1
                )
                SELECT
                    p.id, p.term_id, p.version_tag, p.policy_hash, p.status,
                    p.effective_date, p.approved_at, p.encrypted_payload,
                    pr.id AS rule_id, pr.rule_key, pr.severity, pr.is_relaxable,
                    pr.is_enabled, pr.weight, pr.encrypted_payload AS rule_payload
                FROM policies p
                JOIN active_term t ON t.id = p.term_id
                LEFT JOIN policy_rules pr ON pr.policy_version_id = p.id
                ORDER BY
                    CASE WHEN p.status = 'Approved' THEN 0 WHEN p.status = 'Draft' THEN 1 ELSE 2 END,
                    p.id DESC,
                    pr.severity ASC,
                    pr.rule_key ASC;
                """,
                (requested_term_id,),
            )
        rows = cur.fetchall()

    policies_by_id: dict[int, dict] = {}
    rules_by_policy: dict[int, list[PolicyRuleSchema]] = {}
    for r in rows:
        pid = int(r["id"])
        if pid not in policies_by_id:
            policies_by_id[pid] = r
            rules_by_policy[pid] = []
        if r.get("rule_id") is not None:
            rid = int(r["rule_id"])
            rdata = decrypt_row(cipher, "policy_rules", rid, r["rule_payload"])
            rules_by_policy[pid].append(
                PolicyRuleSchema(
                    rule_key=str(r["rule_key"]),
                    human_name=str(rdata.get("human_name", r["rule_key"])),
                    severity=r["severity"],
                    scope=str(rdata.get("scope", "All offerings")),
                    detail=str(rdata.get("detail", "")),
                    is_relaxable=bool(r["is_relaxable"]),
                    is_enabled=bool(r["is_enabled"]),
                    weight=int(r["weight"]) if r.get("weight") is not None else None,
                )
            )

    return [_build_policy_read(row, rules_by_policy[pid], cipher) for pid, row in policies_by_id.items()]


@router.post("", response_model=PolicyRead, summary="Create versioned constraint policy snapshot")
def create_policy(
    payload: PolicyCreate,
    principal: AdminOrCoordinatorDep,
    conn: DbDep,
    cipher: CipherDep,
) -> PolicyRead:
    with conn.cursor() as cur:
        term_id = payload.term_id or get_active_term_id(cur)
        cur.execute(
            "SELECT id FROM policies WHERE term_id = %s AND version_tag = %s;",
            (term_id, payload.version_tag),
        )
        if cur.fetchone():
            raise ConflictError(f"Policy version '{payload.version_tag}' already exists for this term.")

        policy_hash = sha256_json([r.model_dump() for r in payload.rules])
        pid = next_id(cur, "policies")
        key_id, blob = encrypt_row(
            cipher,
            "policies",
            pid,
            {
                "description": payload.description or "Custom scheduling policy snapshot",
                "preset_name": payload.preset_name,
                "approval_notes": f"Drafted by {principal.display_name}",
            },
        )
        cur.execute(
            """
            INSERT INTO policies (
                id, term_id, version_tag, policy_hash, status, effective_date,
                encryption_key_id, encrypted_payload
            )
            VALUES (%s, %s, %s, %s, 'Draft', CURRENT_DATE, %s, %s)
            RETURNING id, term_id, version_tag, policy_hash, status, effective_date, approved_at, encrypted_payload;
            """,
            (pid, term_id, payload.version_tag, policy_hash, key_id, blob),
        )
        p_row = cur.fetchone()
        assert p_row is not None

        for rule in payload.rules:
            rid = next_id(cur, "policy_rules")
            r_key, r_blob = encrypt_row(
                cipher,
                "policy_rules",
                rid,
                {
                    "human_name": rule.human_name,
                    "scope": rule.scope,
                    "detail": rule.detail,
                },
            )
            cur.execute(
                """
                INSERT INTO policy_rules (
                    id, policy_version_id, rule_key, severity, is_relaxable,
                    is_enabled, weight, encryption_key_id, encrypted_payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    rid,
                    pid,
                    rule.rule_key,
                    rule.severity,
                    rule.is_relaxable,
                    rule.is_enabled,
                    rule.weight,
                    r_key,
                    r_blob,
                ),
            )

        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="CREATE_POLICY",
            resource_type="policy",
            resource_id=pid,
            category="Policy",
            description=f"Created policy version {payload.version_tag} with {len(payload.rules)} rules",
        )
        return _load_policy_read(cur, p_row, cipher)


@router.post("/{policy_id}/approve", response_model=MessageResponse, summary="Approve and lock immutable policy snapshot")
def approve_policy(
    policy_id: int,
    principal: AdminOnlyDep,
    conn: DbDep,
    cipher: CipherDep,
) -> MessageResponse:
    with conn.cursor() as cur:
        cur.execute("SELECT id, term_id, version_tag FROM policies WHERE id = %s;", (policy_id,))
        row = cur.fetchone()
        if row is None:
            raise NotFoundError(f"Policy {policy_id} not found.")
        term_id = int(row["term_id"])
        version_tag = str(row["version_tag"])

        cur.execute(
            "UPDATE policies SET status = 'Archived' WHERE term_id = %s AND status = 'Approved' AND id <> %s;",
            (term_id, policy_id),
        )
        cur.execute(
            """
            UPDATE policies
            SET status = 'Approved', approved_by = %s, approved_at = NOW()
            WHERE id = %s;
            """,
            (principal.user_id, policy_id),
        )
        record_audit_event(
            cur,
            cipher,
            principal,
            term_id=term_id,
            action="APPROVE_POLICY",
            resource_type="policy",
            resource_id=policy_id,
            category="Policy",
            description=f"Approved and locked policy snapshot {version_tag}",
        )
    return MessageResponse(message=f"Policy {version_tag} approved and locked.", scaffold=False)
