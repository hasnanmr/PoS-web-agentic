"""Postgres access (psycopg 3, plain SQL, no ORM) — T-113 session pattern.

- The API and workers connect as role `app_backend`. Prepared statements stay off
  (`prepare_threshold=None`) so a transaction-mode pooler in front of Postgres keeps working.
- The pool guards against connections that hang on the network (the on-prem DB sits behind a
  Tailscale tunnel, where an MTU black hole once froze every pooled connection and took login
  down while `/readyz` stayed green): each borrowed connection is checked first, connections
  are recycled after `max_lifetime`, TCP keepalive + `tcp_user_timeout` drop dead sockets on
  both ends, and `statement_timeout` caps a single query.
- Every unit of work runs in ONE transaction that first sets transaction-local
  settings from the `ActorContext` (`set_config(..., true)`), so RLS sees the
  caller's tenant, user, and actor, and nothing leaks to the next request on a
  pooled connection (Appendix B.4).
- Schema migrations live in `backend/migrations/` (Alembic) and run with an owner role
  over a session connection (`python -m app.tools.migrate`), not through this module.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg_pool import AsyncConnectionPool

from app import schema_version
from app.core.actor import ActorContext

CONNECT_TIMEOUT_SECONDS = 3
# How long a request waits for a free pooled connection before failing.
POOL_WAIT_SECONDS = 10.0
# TCP keepalive: first probe after 30 s idle, then every 10 s, give up after 3 misses.
_KEEPALIVE = {
    "keepalives": 1,
    "keepalives_idle": 30,
    "keepalives_interval": 10,
    "keepalives_count": 3,
}

_SET_CONTEXT = """
select set_config('app.tenant_id', %s, true),
       set_config('app.user_id', %s, true),
       set_config('app.actor', %s, true),
       set_config('app.device_outlet_id', %s, true),
       set_config('app.device_id', %s, true),
       set_config('app.correlation_id', %s, true)
"""


def _configure(conn: psycopg.AsyncConnection) -> None:
    conn.prepare_threshold = None  # transaction pooler: no server-side prepared statements


async def _configure_async(conn: psycopg.AsyncConnection) -> None:
    _configure(conn)


def session_options(
    database_url: str, *, statement_timeout_ms: int, tcp_user_timeout_ms: int
) -> str | None:
    """Server settings sent at connect time (`options`), merged with any already in the URL.

    `tcp_user_timeout` on the server closes a backend whose sent data goes unacknowledged
    (a result set stuck in a broken tunnel), which in turn frees the client connection.
    A value of 0 leaves that setting at the server default.
    """
    parts = [conninfo_to_dict(database_url).get("options") or ""]
    if statement_timeout_ms > 0:
        parts.append(f"-c statement_timeout={statement_timeout_ms}")
    if tcp_user_timeout_ms > 0:
        parts.append(f"-c tcp_user_timeout={tcp_user_timeout_ms}")
    merged = " ".join(p for p in parts if p)
    return merged or None


def create_pool(
    database_url: str,
    *,
    min_size: int = 1,
    max_size: int = 5,
    max_lifetime_seconds: float = 1800.0,
    statement_timeout_ms: int = 30_000,
    tcp_user_timeout_ms: int = 30_000,
) -> AsyncConnectionPool:
    """Create (but do not open) the shared pool. Open it in the app lifespan."""
    kwargs: dict[str, object] = {
        "connect_timeout": CONNECT_TIMEOUT_SECONDS,
        "autocommit": False,
        **_KEEPALIVE,
    }
    if tcp_user_timeout_ms > 0:
        kwargs["tcp_user_timeout"] = tcp_user_timeout_ms  # client side (libpq)
    options = session_options(
        database_url,
        statement_timeout_ms=statement_timeout_ms,
        tcp_user_timeout_ms=tcp_user_timeout_ms,
    )
    if options:
        kwargs["options"] = options
    return AsyncConnectionPool(
        conninfo=database_url,
        min_size=min_size,
        max_size=max_size,
        open=False,
        configure=_configure_async,
        check=AsyncConnectionPool.check_connection,
        timeout=POOL_WAIT_SECONDS,
        max_lifetime=max_lifetime_seconds,
        kwargs=kwargs,
    )


async def set_context(conn: psycopg.AsyncConnection, ctx: ActorContext) -> None:
    """Set the transaction-local request context. Call inside an open transaction."""
    s = ctx.session_settings()
    await conn.execute(
        _SET_CONTEXT,
        (
            s["app.tenant_id"],
            s["app.user_id"],
            s["app.actor"],
            s["app.device_outlet_id"],
            s["app.device_id"],
            s["app.correlation_id"],
        ),
    )


@asynccontextmanager
async def transaction(
    pool: AsyncConnectionPool, ctx: ActorContext
) -> AsyncIterator[psycopg.AsyncConnection]:
    """One unit of work: borrow a connection, open a transaction, set the context.

    Commits on success, rolls back on any exception.
    """
    async with pool.connection() as conn, conn.transaction():
        await set_context(conn, ctx)
        yield conn


@asynccontextmanager
async def connect(database_url: str) -> AsyncIterator[psycopg.AsyncConnection]:
    """Open a short-lived autocommit connection (health checks, CLI)."""
    conn = await psycopg.AsyncConnection.connect(
        database_url, connect_timeout=CONNECT_TIMEOUT_SECONDS, autocommit=True
    )
    _configure(conn)
    try:
        yield conn
    finally:
        await conn.close()


async def ping(database_url: str) -> None:
    """Raise if the database cannot be reached or cannot run `select 1`."""
    async with connect(database_url) as conn:
        await conn.execute("select 1")


async def ping_pool(pool: AsyncConnectionPool, *, wait_seconds: float = 3.0) -> None:
    """Raise if no pooled connection is free within `wait_seconds` or it cannot run `select 1`.

    Unlike `ping`, this sees what requests see: a pool full of stuck connections fails here.
    """
    async with pool.connection(timeout=wait_seconds) as conn:
        await conn.execute("select 1")


async def schema_revision(database_url: str) -> str | None:
    """Applied Alembic revision (None if never migrated). See app.schema_version."""
    async with connect(database_url) as conn:
        return await schema_version.database_revision(conn)
