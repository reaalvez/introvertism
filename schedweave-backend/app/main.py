from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.crypto import build_cipher
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.services.db_helpers import REQUEST_TERM_ID

logger = logging.getLogger("schedweave.api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    cipher = build_cipher(settings)
    app.state.cipher = cipher
    logger.info(
        "Starting %s (env=%s, tz=%s, encryption=AES-256-GCM key_id=%s)",
        settings.app_name,
        settings.app_env,
        settings.default_timezone,
        cipher.active_key_id,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(debug=cfg.app_debug)

    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        description=(
            "SchedWeave REST API — Hybrid Joint-Model CP-SAT & Adaptive ALNS "
            "Timetabling Platform with Minimal-Change Repair and AES-256-GCM Data Encryption."
        ),
        debug=cfg.app_debug,
        lifespan=lifespan,
    )
    app.state.settings = cfg

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def bind_requested_term_context(request: Request, call_next):  # type: ignore[no-untyped-def]
        raw_term = request.headers.get("X-Term-Id")
        parsed_term: int | None = None
        if raw_term:
            try:
                val = int(raw_term)
                if val > 0:
                    parsed_term = val
            except ValueError:
                parsed_term = None
        token = REQUEST_TERM_ID.set(parsed_term)
        try:
            return await call_next(request)
        finally:
            REQUEST_TERM_ID.reset(token)

    register_exception_handlers(app)
    app.include_router(api_router, prefix=cfg.api_v1_prefix)

    @app.get("/", tags=["Root"], summary="API root metadata")
    def read_root() -> dict[str, str]:
        return {
            "service": cfg.app_name,
            "docs": "/docs",
            "api_v1": cfg.api_v1_prefix,
            "encryption": "AES-256-GCM",
        }

    return app


app = create_app()
