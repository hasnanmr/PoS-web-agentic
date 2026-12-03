from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from app import db, schema_version
from app.config import load_settings
from app.main import create_app


def make_client(**overrides: object) -> TestClient:
    return TestClient(create_app(load_settings(**overrides)))


def test_healthz() -> None:
    response = make_client().get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "env": "local", "version": "unknown"}


NOT_CONFIGURED = {
    "database": "not_configured",
    "database_pool": "not_configured",
    "migrations": "not_configured",
    "auth": "not_configured",
    "storage": "not_configured",
}


class FakeVerifier:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    def check_keys(self) -> int:
        if self.error:
            raise self.error
        return 1


class FakeStorage:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.buckets: list[str] = []

    def ping(self, bucket: str) -> None:
        self.buckets.append(bucket)
        if self.error:
            raise self.error


def ready_client(
    monkeypatch: pytest.MonkeyPatch,
    *,
    pool_error: Exception | None = None,
    auth_error: Exception | None = None,
    storage_error: Exception | None = None,
    revision: str | object | None = ...,
) -> tuple[TestClient, FakeStorage]:
    """A client whose dependencies all answer (database at head), unless told otherwise."""
    head = schema_version.classify(None).code
    applied = head if revision is ... else revision

    async def fake_revision(url: str) -> object:
        return applied

    async def fake_ping(url: str) -> None:
        return None

    async def fake_ping_pool(pool: object, *, wait_seconds: float = 3.0) -> None:
        if pool_error:
            raise pool_error

    monkeypatch.setattr(db, "ping", fake_ping)
    monkeypatch.setattr(db, "ping_pool", fake_ping_pool)
    monkeypatch.setattr(db, "schema_revision", fake_revision)
    storage = FakeStorage(storage_error)
    client = make_client(database_url="postgresql://pos@localhost:5432/pos")
    state = client.app.state  # type: ignore[attr-defined]
    state.db_pool = object()
    state.token_verifier = FakeVerifier(auth_error)
    state.storage = storage
    return client, storage


def test_readyz_without_dependencies_reports_not_configured() -> None:
    response = make_client().get("/readyz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": NOT_CONFIGURED,
        "latency_ms": {},
        "version": "unknown",
    }


def test_readyz_all_dependencies_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    client, storage = ready_client(monkeypatch)
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"] == dict.fromkeys(NOT_CONFIGURED, "ok")
    assert set(body["latency_ms"]) == set(NOT_CONFIGURED)
    assert storage.buckets == ["menu-photos"]
    head = schema_version.classify(None).code
    assert body["schema"] == {"status": "ok", "database": head, "code": head}


@pytest.mark.parametrize("revision", [None, "20261117000100"])
def test_readyz_database_behind_head_returns_503(
    monkeypatch: pytest.MonkeyPatch, revision: str | None
) -> None:
    # Never migrated (None) or an older revision: the pre-deploy migration did not run
    # (2026-12-02: deploy green while the on-prem database was empty).
    client, _ = ready_client(monkeypatch, revision=revision)
    response = client.get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"]["migrations"] == "behind"
    assert body["schema"]["database"] == revision


def test_readyz_database_ahead_stays_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    # Previous deployment during a rollout, or after a rollback: migrations are additive.
    client, _ = ready_client(monkeypatch, revision="29991231000000")
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["checks"]["migrations"] == "ok"
    assert response.json()["schema"]["status"] == "ahead"


def test_readyz_with_unreachable_database_returns_503() -> None:
    # Port 1 on localhost refuses connections immediately.
    client = make_client(database_url="postgresql://pos@127.0.0.1:1/pos")
    response = client.get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"]["database"] == "error"


def test_readyz_reports_exhausted_pool_as_503(monkeypatch: pytest.MonkeyPatch) -> None:
    # A fresh connection works but the request pool has no free connection: requests would
    # time out, so readiness must fail too (2026-12-02 outage: /readyz green, login 500).
    client, _ = ready_client(monkeypatch, pool_error=TimeoutError("no free connection"))
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["checks"]["database_pool"] == "error"
    assert response.json()["checks"]["database"] == "ok"


def test_readyz_without_signing_keys_returns_503(monkeypatch: pytest.MonkeyPatch) -> None:
    client, _ = ready_client(monkeypatch, auth_error=OSError("jwks down"))
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["checks"]["auth"] == "error"


def test_readyz_storage_down_is_reported_but_still_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = ready_client(monkeypatch, storage_error=OSError("storage down"))
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["checks"]["storage"] == "error"


def test_readyz_times_out_a_hanging_check(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.api import health

    async def hang(pool: object, *, wait_seconds: float = 3.0) -> None:
        await asyncio.sleep(10)

    client, _ = ready_client(monkeypatch)
    monkeypatch.setattr(db, "ping_pool", hang)
    monkeypatch.setattr(health, "CHECK_TIMEOUT_SECONDS", 0.05)
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["checks"]["database_pool"] == "error"


def test_cors_allows_configured_origin() -> None:
    client = make_client(cors_origins=["http://localhost:5170"])
    response = client.options(
        "/healthz",
        headers={"Origin": "http://localhost:5170", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5170"


def test_build_sha_comes_from_the_ci_stamp(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app import version

    stamp = tmp_path / "BUILD_SHA"
    monkeypatch.setattr(version, "_FILE", stamp)
    assert version.build_sha() == "unknown"
    stamp.write_text("d50e05d6c594b3ae33b745acd0a920ad1b874aee\n")
    assert version.build_sha() == "d50e05d6c594b3ae33b745acd0a920ad1b874aee"
