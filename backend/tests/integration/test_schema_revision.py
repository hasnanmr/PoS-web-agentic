"""/readyz migrations check against a real database (ADR 0002)."""

from __future__ import annotations

import json
import os

import pytest

from app import db, schema_version
from app.tools import migrate

ADMIN_URL = os.environ.get("TEST_DATABASE_URL")
APP_URL = os.environ.get("TEST_APP_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not (ADMIN_URL and APP_URL), reason="TEST_DATABASE_URL / TEST_APP_DATABASE_URL not set"
)


async def test_app_backend_reads_the_revision_and_it_is_head() -> None:
    assert APP_URL
    revision = await db.schema_revision(APP_URL)
    status = schema_version.classify(revision)
    assert status.status == "ok" and revision == status.code


def test_migrate_logs_target_without_password(monkeypatch, capsys) -> None:
    assert ADMIN_URL
    url = ADMIN_URL.replace("postgresql://postgres@", "postgresql://postgres:s3cret-pw@", 1)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", url)
    assert migrate.main(["--check"]) == 0
    out = capsys.readouterr().out
    assert "s3cret-pw" not in out
    lines = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
    start = next(e for e in lines if e["msg"] == "migrate start")
    assert start["service"] == "migrate" and start["mode"] == "check"
    assert set(start["target"]) >= {"host", "dbname", "user"}
    assert any(e["msg"] == "up to date, nothing to apply" for e in lines)


def test_migrate_without_url_logs_and_fails(monkeypatch, capsys) -> None:
    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    assert migrate.main([]) == 1
    assert '"migrate failed"' in capsys.readouterr().out
