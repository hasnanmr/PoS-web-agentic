"""Hung-connection guards on the shared pool (app.db.create_pool)."""

from __future__ import annotations

from psycopg_pool import AsyncConnectionPool

from app import db

URL = "postgresql://app_backend@db.internal:5432/thinker"


def test_session_options_sets_server_timeouts() -> None:
    assert (
        db.session_options(URL, statement_timeout_ms=30000, tcp_user_timeout_ms=20000)
        == "-c statement_timeout=30000 -c tcp_user_timeout=20000"
    )


def test_session_options_keeps_options_from_url() -> None:
    url = URL + "?options=-c%20search_path%3Dapp"
    assert (
        db.session_options(url, statement_timeout_ms=1000, tcp_user_timeout_ms=0)
        == "-c search_path=app -c statement_timeout=1000"
    )


def test_session_options_zero_disables() -> None:
    assert db.session_options(URL, statement_timeout_ms=0, tcp_user_timeout_ms=0) is None


def test_create_pool_checks_recycles_and_keeps_alive() -> None:
    pool = db.create_pool(URL, max_lifetime_seconds=900, tcp_user_timeout_ms=15000)
    assert pool._check == AsyncConnectionPool.check_connection
    assert pool.max_lifetime == 900
    assert pool.timeout == db.POOL_WAIT_SECONDS
    assert pool.kwargs["keepalives"] == 1
    assert pool.kwargs["tcp_user_timeout"] == 15000
    assert "-c tcp_user_timeout=15000" in pool.kwargs["options"]
