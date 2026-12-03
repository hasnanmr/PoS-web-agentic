"""Liveness and readiness probes."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter, Request, Response, status

from app import db
from app.config import Settings
from app.version import BUILD_SHA

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)

# Each readiness check gets this long before it counts as an error.
CHECK_TIMEOUT_SECONDS = 5.0
# Order of the checks in the response.
CHECK_NAMES = ("database", "database_pool", "auth", "storage")
# Checks that only degrade one feature: reported, but never turn readiness into 503.
NON_CRITICAL = frozenset({"storage"})

Probe = Callable[[], Awaitable[object]]


@router.get("/healthz")
async def healthz(request: Request) -> dict[str, Any]:
    """Liveness: the process is up and serving requests. Never touches dependencies."""
    settings: Settings = request.app.state.settings
    return {"status": "ok", "env": settings.app_env, "version": BUILD_SHA}


async def _run(name: str, probe: Probe | None) -> tuple[str, str, int | None]:
    """Run one probe with a timeout: (name, "ok" | "error" | "not_configured", latency ms)."""
    if probe is None:
        return name, "not_configured", None
    started = time.perf_counter()
    try:
        await asyncio.wait_for(probe(), CHECK_TIMEOUT_SECONDS)
        result = "ok"
    except Exception as exc:  # any driver/network/timeout error means "not ready"
        logger.warning("readiness check failed", extra={"check": name, "error": repr(exc)})
        result = "error"
    return name, result, round((time.perf_counter() - started) * 1000)


def _probes(request: Request) -> dict[str, Probe | None]:
    state = request.app.state
    settings: Settings = state.settings
    url = str(settings.database_url) if settings.database_url is not None else None
    pool = getattr(state, "db_pool", None)
    verifier = getattr(state, "token_verifier", None)
    storage = getattr(state, "storage", None)
    bucket = settings.menu_photo_bucket
    return {
        "database": (lambda: db.ping(url)) if url else None,
        "database_pool": (lambda: db.ping_pool(pool)) if pool is not None else None,
        "auth": (lambda: asyncio.to_thread(verifier.check_keys)) if verifier else None,
        "storage": (lambda: asyncio.to_thread(storage.ping, bucket))
        if storage is not None and hasattr(storage, "ping")
        else None,
    }


@router.get("/readyz")
async def readyz(request: Request, response: Response) -> dict[str, Any]:
    """Readiness: everything the API needs to serve requests is reachable.

    - database: a fresh connection to Postgres (tunnel and on-prem DB up).
    - database_pool: a connection from the request pool. Stuck pooled connections break
      every request while a fresh connection still works (2026-12-02 outage).
    - auth: Supabase JWKS signing keys available; without them every login fails.
    - storage: Supabase Storage bucket reachable (menu photos). Non-critical: reported only.
    """
    probes = _probes(request)
    results = await asyncio.gather(*(_run(name, probes[name]) for name in CHECK_NAMES))
    checks = {name: result for name, result, _ in results}
    latency = {name: ms for name, _, ms in results if ms is not None}

    ready = all(
        value in {"ok", "not_configured"}
        for name, value in checks.items()
        if name not in NON_CRITICAL
    )
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ok" if ready else "unavailable",
        "checks": checks,
        "latency_ms": latency,
        "version": BUILD_SHA,
    }
