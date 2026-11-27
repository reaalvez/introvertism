from app.core.config import Settings
from app.core.crypto import AES256GCMCipher
from app.db.connection import check_database_health
from app.schemas.common import DatabaseHealthResponse, HealthResponse


class HealthService:
    """Provides liveness, crypto readiness, and PostgreSQL connectivity checks."""

    def __init__(self, settings: Settings, cipher: AES256GCMCipher) -> None:
        self._settings = settings
        self._cipher = cipher

    def get_app_health(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=self._settings.app_name,
            environment=self._settings.app_env,
            timezone=self._settings.default_timezone,
            encryption=f"AES-256-GCM (key_id={self._cipher.active_key_id})",
        )

    def get_database_health(self) -> DatabaseHealthResponse:
        result = check_database_health(self._settings)
        return DatabaseHealthResponse(**result)
