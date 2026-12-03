"""FastAPI application factory for the API process.

Run locally:  uv run uvicorn app.main:create_app --factory --reload
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.api import health
from app.api.errors import install_error_handlers
from app.api.v1 import device, me, public_outlet, public_table
from app.api.v1.ops import attendance as ops_attendance
from app.api.v1.ops import bills as ops_bills
from app.api.v1.ops import orders as ops_orders
from app.api.v1.ops import proofs as ops_proofs
from app.api.v1.ops import purchase_orders as ops_purchase_orders
from app.api.v1.ops import qris as ops_qris
from app.api.v1.ops import reservations as ops_reservations
from app.api.v1.ops import stock as ops_stock
from app.api.v1.owner import (
    attendance,
    audit_log,
    catalog,
    dashboard,
    finance,
    onboarding,
    outlets,
    purchase_orders,
    recommendations,
    staff,
    stock,
    tables,
)
from app.auth.principal import PgUserDirectory, UserDirectory
from app.auth.supabase_admin import AuthAdmin, SupabaseAdmin
from app.auth.tokens import JwksCache, TokenVerifier, http_jwks_fetcher
from app.config import Settings, get_settings
from app.core import crypto
from app.core.agent import tracing
from app.core.agent.gateway import ModelFactory, openai_model_factory
from app.logging import configure_logging
from app.storage import ObjectStorage, SupabaseStorage

logger = logging.getLogger(__name__)


def build_token_verifier(settings: Settings) -> TokenVerifier | None:
    if settings.supabase_jwks_url is None or settings.supabase_jwt_issuer is None:
        return None
    jwks = JwksCache(
        http_jwks_fetcher(str(settings.supabase_jwks_url)),
        ttl_seconds=settings.jwks_cache_seconds,
    )
    return TokenVerifier(
        jwks,
        issuer=settings.supabase_jwt_issuer,
        audience=settings.supabase_jwt_audience,
        algorithms=settings.jwt_algorithms,
    )


def build_auth_admin(settings: Settings) -> AuthAdmin | None:
    if settings.supabase_url is None or settings.supabase_service_role_key is None:
        return None
    return SupabaseAdmin(
        str(settings.supabase_url), settings.supabase_service_role_key.get_secret_value()
    )


def build_storage(settings: Settings) -> ObjectStorage | None:
    if settings.supabase_url is None or settings.supabase_service_role_key is None:
        return None
    return SupabaseStorage(
        str(settings.supabase_url), settings.supabase_service_role_key.get_secret_value()
    )


def create_app(
    settings: Settings | None = None,
    *,
    token_verifier: TokenVerifier | None = None,
    user_directory: UserDirectory | None = None,
    auth_admin: AuthAdmin | None = None,
    storage: ObjectStorage | None = None,
    agent_model: ModelFactory | None = None,
) -> FastAPI:
    """Build the app. Tests may inject a verifier, a user directory, and the agent model."""
    settings = settings or get_settings()
    configure_logging(settings.log_level, service="api", app_env=settings.app_env)
    crypto.configure(
        settings.data_encryption_key.get_secret_value() if settings.data_encryption_key else None
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pool = None
        if settings.database_url is not None:
            pool = db.create_pool(
                str(settings.database_url),
                min_size=settings.db_pool_min_size,
                max_size=settings.db_pool_max_size,
                max_lifetime_seconds=settings.db_pool_max_lifetime_seconds,
                statement_timeout_ms=settings.db_statement_timeout_ms,
                tcp_user_timeout_ms=settings.db_tcp_user_timeout_ms,
            )
            await pool.open(wait=False)
            app.state.db_pool = pool
            if app.state.user_directory is None:
                app.state.user_directory = PgUserDirectory(pool)
        try:
            yield
        finally:
            tracing.flush()
            if pool is not None:
                await pool.close()

    app = FastAPI(
        title="SME POS API",
        version="0.1.0",
        docs_url="/docs" if settings.app_env in {"local", "demo"} else None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.db_pool = None
    app.state.token_verifier = token_verifier or build_token_verifier(settings)
    app.state.user_directory = user_directory
    app.state.auth_admin = auth_admin or build_auth_admin(settings)
    app.state.storage = storage or build_storage(settings)
    app.state.agent_model = agent_model or openai_model_factory(settings)
    tracing.configure(settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(me.router)
    app.include_router(onboarding.router)
    app.include_router(outlets.router)
    app.include_router(staff.router)
    app.include_router(catalog.router)
    app.include_router(recommendations.router)
    app.include_router(ops_stock.router)
    app.include_router(stock.router)
    app.include_router(ops_orders.router)
    app.include_router(ops_bills.router)
    app.include_router(ops_proofs.router)
    app.include_router(ops_qris.router)
    app.include_router(finance.router)
    app.include_router(audit_log.router)
    app.include_router(dashboard.router)
    app.include_router(ops_purchase_orders.router)
    app.include_router(purchase_orders.router)
    app.include_router(tables.router)
    app.include_router(ops_reservations.router)
    app.include_router(attendance.router)
    app.include_router(device.router)
    app.include_router(public_table.router)
    app.include_router(public_outlet.router)
    app.include_router(ops_attendance.router)

    logger.info(
        "api configured",
        extra={
            "timezone": settings.default_timezone,
            "db_configured": bool(settings.database_url),
            "auth_configured": app.state.token_verifier is not None,
            "agent_configured": settings.agent_configured,
            "agent_tracing": tracing.enabled(),
        },
    )
    if settings.agent_config_warning:
        logger.warning(settings.agent_config_warning)
    return app
