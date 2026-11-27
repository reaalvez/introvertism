from fastapi import APIRouter

from app.api.deps import HealthServiceDep
from app.schemas.common import DatabaseHealthResponse, HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse, summary="Application & encryption health")
def get_health(health_service: HealthServiceDep) -> HealthResponse:
    return health_service.get_app_health()


@router.get("/db", response_model=DatabaseHealthResponse, summary="PostgreSQL connectivity check")
def get_database_health(health_service: HealthServiceDep) -> DatabaseHealthResponse:
    return health_service.get_database_health()
