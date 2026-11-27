from fastapi import APIRouter

from app.api.routes import (
    analytics,
    audit,
    auth,
    catalog,
    dashboard,
    diagnostics,
    experiments,
    exports,
    faculty,
    health,
    imports,
    policies,
    portal,
    repairs,
    rooms,
    schedules,
    search,
    solver_runs,
    terms,
)

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(terms.router)
api_router.include_router(catalog.router)
api_router.include_router(faculty.router)
api_router.include_router(rooms.router)
api_router.include_router(policies.router)
api_router.include_router(imports.router)
api_router.include_router(solver_runs.router)
api_router.include_router(schedules.router)
api_router.include_router(repairs.router)
api_router.include_router(diagnostics.router)
api_router.include_router(analytics.router)
api_router.include_router(experiments.router)
api_router.include_router(exports.router)
api_router.include_router(portal.router)
api_router.include_router(audit.router)
api_router.include_router(search.router)
