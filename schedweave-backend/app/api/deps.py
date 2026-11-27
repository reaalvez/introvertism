from collections.abc import Callable
from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.crypto import AES256GCMCipher, get_cipher
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import AuthenticatedPrincipal, Role
from app.services.health_service import HealthService

SettingsDep = Annotated[Settings, Depends(get_settings)]
CipherDep = Annotated[AES256GCMCipher, Depends(get_cipher)]


def get_health_service(settings: SettingsDep, cipher: CipherDep) -> HealthService:
    return HealthService(settings=settings, cipher=cipher)


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]


def get_current_principal() -> AuthenticatedPrincipal:
    """Authentication dependency placeholder; will verify signed JWT/session in Phase 1."""
    raise UnauthorizedError("Authentication token verification is not yet enabled.")


def require_roles(*allowed_roles: Role) -> Callable[..., AuthenticatedPrincipal]:
    """Server-side RBAC dependency factory enforcing PRD FR-01 / FR-AUTH-1."""

    def _checker(
        principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    ) -> AuthenticatedPrincipal:
        if not principal.has_any_role(*allowed_roles):
            raise ForbiddenError(
                f"Role '{principal.role}' is not authorized for this operation."
            )
        return principal

    return _checker
