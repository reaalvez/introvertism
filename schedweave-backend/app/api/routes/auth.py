from fastapi import APIRouter

from app.core.exceptions import NotImplementedDomainError
from app.schemas.auth import AuthUserRead, LoginRequest, TokenResponse
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/auth", tags=["Identity & Auth"])


@router.post("/login", response_model=TokenResponse, summary="Authenticate and issue session/JWT")
def login(payload: LoginRequest) -> TokenResponse:
    _ = payload
    raise NotImplementedDomainError("POST /api/v1/auth/login")


@router.post("/logout", response_model=MessageResponse, summary="Invalidate active session")
def logout() -> MessageResponse:
    raise NotImplementedDomainError("POST /api/v1/auth/logout")


@router.get("/me", response_model=AuthUserRead, summary="Fetch authenticated user and RBAC scopes")
def get_me() -> AuthUserRead:
    raise NotImplementedDomainError("GET /api/v1/auth/me")
