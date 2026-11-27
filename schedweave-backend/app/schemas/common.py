from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    timezone: str
    encryption: str


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str | None = None
    server_version: str | None = None
    detail: str | None = None


class PaginationMeta(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=200)
    total: int = Field(default=0, ge=0)


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    meta: PaginationMeta


class MessageResponse(BaseModel):
    message: str
    scaffold: bool = True
