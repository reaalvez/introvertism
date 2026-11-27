from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base domain exception translated into structured JSON API errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "APP_ERROR",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: dict | None = None) -> None:
        super().__init__(
            message,
            code="NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict", details: dict | None = None) -> None:
        super().__init__(
            message,
            code="CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class OptimisticLockError(ConflictError):
    """Raised when an override or publish targets a stale revision (PRD §15)."""

    def __init__(self, resource: str, expected_revision: int, actual_revision: int) -> None:
        super().__init__(
            f"{resource} was modified concurrently. Reload and retry.",
            details={
                "expected_revision": expected_revision,
                "actual_revision": actual_revision,
            },
        )
        self.code = "STALE_REVISION"


class ForbiddenError(AppError):
    def __init__(self, message: str = "Access denied", details: dict | None = None) -> None:
        super().__init__(
            message,
            code="FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required", details: dict | None = None) -> None:
        super().__init__(
            message,
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class EncryptionError(AppError):
    def __init__(self, message: str = "Cryptographic operation failed") -> None:
        super().__init__(
            message,
            code="ENCRYPTION_ERROR",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class NotImplementedDomainError(AppError):
    def __init__(self, feature: str) -> None:
        super().__init__(
            f"{feature} is scaffolded and not yet implemented.",
            code="NOT_IMPLEMENTED",
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
        )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        payload: dict[str, object] = {
            "error": {
                "code": exc.code,
                "message": exc.message,
            }
        }
        if exc.details is not None:
            payload["error"]["details"] = exc.details  # type: ignore[index]
        return JSONResponse(status_code=exc.status_code, content=payload)
