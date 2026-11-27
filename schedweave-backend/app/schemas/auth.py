from pydantic import BaseModel, EmailStr

from app.core.security import Role


class AuthUserRead(BaseModel):
    user_id: int
    email: EmailStr
    display_name: str
    avatar: str
    role: Role
    department_ids: list[int] = []
    allowed_pages: list[str]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: AuthUserRead
