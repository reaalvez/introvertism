from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

import anyio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.crypto import build_cipher
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.connection import close_all_pools, get_pool
from app.services.db_helpers import REQUEST_TERM_ID

logger = logging.getLogger("schedweave.api")


class TermContextMiddleware:
    """Pure ASGI middleware binding optional `X-Term-Id` header into `REQUEST_TERM_ID`."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        parsed_term: int | None = None
        for key, value in scope.get("headers") or ():
            if key == b"x-term-id":
                try:
                    val = int(value.decode("ascii"))
                    if val > 0:
                        parsed_term = val
                except (UnicodeDecodeError, ValueError):
                    parsed_term = None
                break

        token = REQUEST_TERM_ID.set(parsed_term)
        try:
            await self.app(scope, receive, send)
        finally:
            REQUEST_TERM_ID.reset(token)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    cipher = build_cipher(settings)
    app.state.cipher = cipher
    limiter = anyio.to_thread.current_default_thread_limiter()
    if limiter.total_tokens < settings.db_pool_max_size:
        limiter.total_tokens = settings.db_pool_max_size
    get_pool(settings).warm_up()
    logger.info(
        "Starting %s (env=%s, tz=%s, encryption=AES-256-GCM key_id=%s, db_pool=%d..%d)",
        settings.app_name,
        settings.app_env,
        settings.default_timezone,
        cipher.active_key_id,
        settings.db_pool_min_size,
        settings.db_pool_max_size,
    )
    yield
    close_all_pools()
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

    app.add_middleware(TermContextMiddleware)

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
