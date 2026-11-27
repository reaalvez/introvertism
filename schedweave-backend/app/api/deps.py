from collections.abc import Callable
from typing import Annotated, Any

import psycopg
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.auth_tokens import decode_access_token
from app.core.config import Settings, get_settings
from app.core.crypto import AES256GCMCipher, EncryptionContext, get_cipher
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import AuthenticatedPrincipal, Role
from app.db.connection import get_db
from app.services.health_service import HealthService

bearer_scheme = HTTPBearer(auto_error=False)

SettingsDep = Annotated[Settings, Depends(get_settings)]
CipherDep = Annotated[AES256GCMCipher, Depends(get_cipher)]
DbDep = Annotated[psycopg.Connection[dict[str, Any]], Depends(get_db)]


def get_health_service(settings: SettingsDep, cipher: CipherDep) -> HealthService:
    return HealthService(settings=settings, cipher=cipher)


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]


def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    conn: DbDep,
    settings: SettingsDep,
    cipher: CipherDep,
) -> AuthenticatedPrincipal:
    """Verify Bearer JWT and hydrate the authenticated principal from AES-256-GCM DB rows."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer authentication token.")

    claims = decode_access_token(credentials.credentials, settings=settings)
    try:
        user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError("Invalid token subject.") from exc

    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, status, encrypted_payload FROM users WHERE id = %s;",
            (user_id,),
        )
        user_row = cur.fetchone()
        if user_row is None or user_row["status"] != "Active":
            raise UnauthorizedError("Account is inactive or no longer exists.")

        cur.execute(
            "SELECT role, department_id FROM role_assignments WHERE user_id = %s ORDER BY id;",
            (user_id,),
        )
        role_rows = cur.fetchall()

        cur.execute("SELECT id FROM faculty WHERE user_id = %s LIMIT 1;", (user_id,))
        faculty_row = cur.fetchone()

    if not role_rows:
        raise ForbiddenError("Account has no assigned roles.")

    decrypted = cipher.decrypt_json(
        bytes(user_row["encrypted_payload"]),
        context=EncryptionContext(table="users", column="encrypted_payload", record_id=user_id),
    )

    primary_role = Role(role_rows[0]["role"])
    dept_ids = tuple(int(r["department_id"]) for r in role_rows if r["department_id"] is not None)
    return AuthenticatedPrincipal(
        user_id=user_id,
        auth_subject=str(decrypted.get("auth_subject", f"local:{decrypted['email']}")),
        email=str(decrypted["email"]),
        display_name=str(decrypted["display_name"]),
        avatar=str(decrypted["avatar_initials"]),
        role=primary_role,
        department_ids=dept_ids,
        faculty_id=int(faculty_row["id"]) if faculty_row else None,
    )


CurrentPrincipalDep = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]


def require_roles(*allowed_roles: Role) -> Callable[..., AuthenticatedPrincipal]:
    """Server-side RBAC dependency factory enforcing PRD FR-01 / FR-AUTH-1."""

    def _checker(principal: CurrentPrincipalDep) -> AuthenticatedPrincipal:
        if not principal.has_any_role(*allowed_roles):
            raise ForbiddenError(
                f"Role '{principal.role}' is not authorized for this operation."
            )
        return principal

    return _checker


AdminOrCoordinatorDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles(Role.ADMINISTRATOR, Role.COORDINATOR, Role.REGISTRAR)),
]
AdminOnlyDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles(Role.ADMINISTRATOR, Role.REGISTRAR)),
]
ResearcherOrAdminDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles(Role.RESEARCHER, Role.ADMINISTRATOR, Role.COORDINATOR)),
]
