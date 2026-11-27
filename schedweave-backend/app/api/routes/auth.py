from fastapi import APIRouter

from app.api.deps import CipherDep, CurrentPrincipalDep, DbDep, SettingsDep
from app.core.auth_tokens import create_access_token, verify_password
from app.core.crypto import EncryptionContext
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import Role, get_allowed_pages
from app.schemas.auth import AuthUserRead, LoginRequest, TokenResponse
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/auth", tags=["Identity & Auth"])


@router.post("/login", response_model=TokenResponse, summary="Authenticate and issue signed JWT")
def login(
    payload: LoginRequest,
    conn: DbDep,
    settings: SettingsDep,
    cipher: CipherDep,
) -> TokenResponse:
    email_idx = cipher.blind_index(str(payload.email), purpose="users.email")
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, password_hash, status, encrypted_payload
            FROM users
            WHERE email_blind_idx = %s;
            """,
            (email_idx,),
        )
        user_row = cur.fetchone()
        if user_row is None or not verify_password(payload.password, user_row["password_hash"]):
            raise UnauthorizedError("Invalid email address or password.")
        if user_row["status"] != "Active":
            raise ForbiddenError("This account is not active.")

        user_id = int(user_row["id"])
        cur.execute(
            "SELECT role, department_id FROM role_assignments WHERE user_id = %s ORDER BY id;",
            (user_id,),
        )
        role_rows = cur.fetchall()

    if not role_rows:
        raise ForbiddenError("Account has no assigned roles.")

    decrypted = cipher.decrypt_json(
        bytes(user_row["encrypted_payload"]),
        context=EncryptionContext(table="users", column="encrypted_payload", record_id=user_id),
    )
    role = Role(role_rows[0]["role"])
    department_ids = [int(r["department_id"]) for r in role_rows if r["department_id"] is not None]
    token, expires_in = create_access_token(
        user_id=user_id,
        email=str(decrypted["email"]),
        role=role,
        department_ids=department_ids,
        settings=settings,
    )
    return TokenResponse(
        access_token=token,
        expires_in_seconds=expires_in,
        user=AuthUserRead(
            user_id=user_id,
            email=str(decrypted["email"]),
            display_name=str(decrypted["display_name"]),
            avatar=str(decrypted["avatar_initials"]),
            role=role,
            department_ids=department_ids,
            allowed_pages=list(get_allowed_pages(role)),
        ),
    )


@router.post("/logout", response_model=MessageResponse, summary="End authenticated session")
def logout(_principal: CurrentPrincipalDep) -> MessageResponse:
    return MessageResponse(message="Signed out successfully.", scaffold=False)


@router.get("/me", response_model=AuthUserRead, summary="Fetch authenticated user and RBAC scopes")
def get_me(principal: CurrentPrincipalDep) -> AuthUserRead:
    return AuthUserRead(
        user_id=principal.user_id,
        email=principal.email,
        display_name=principal.display_name,
        avatar=principal.avatar,
        role=principal.role,
        department_ids=list(principal.department_ids),
        allowed_pages=list(get_allowed_pages(principal.role)),
    )
