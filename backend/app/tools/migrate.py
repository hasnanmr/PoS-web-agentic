"""Apply pending schema migrations (Alembic) to the database at MIGRATION_DATABASE_URL.

    uv run python -m app.tools.migrate            # upgrade to head; no-op when up to date
    uv run python -m app.tools.migrate --dry-run  # only list what would run
    uv run python -m app.tools.migrate --check    # exit 1 if migrations are pending

Use an owner role (e.g. `postgres`), never the app_backend URL the API uses. In production
this runs as the backend's Railway pre-deploy command (backend/railway.toml) against the
on-prem database through the `postgres-proxy` service (ADR 0002). Behind a pooler, use
session mode, not transaction mode.

Adoption: databases migrated before Alembic (with the Supabase CLI, history in
`supabase_migrations.schema_migrations`) are stamped at the newest revision recorded
there, so only later revisions run. Revision ids are the 14-digit SQL file prefixes.

Logs are JSON lines on stdout (like the API): the target database (host, port, database,
user; never the password), current revision, head, each revision applied (Alembic's
"Running upgrade" lines), and the result. A failure logs "migrate failed" and exits 1, which
stops the Railway deploy.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from psycopg.conninfo import conninfo_to_dict
from sqlalchemy import create_engine, pool

from app.logging import configure_logging

logger = logging.getLogger("app.tools.migrate")

VERSION_SCHEMA = "alembic"
BACKEND_DIR = Path(__file__).resolve().parents[2]


def database_url() -> str:
    url = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("MIGRATION_DATABASE_URL is not set (owner role, session mode)")
    return url


def sqlalchemy_url() -> str:
    url = database_url()
    for prefix in ("postgresql+psycopg://", "postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    raise SystemExit("MIGRATION_DATABASE_URL must be a postgresql:// URL")


def _libpq_url() -> str:
    return sqlalchemy_url().replace("postgresql+psycopg://", "postgresql://", 1)


def target() -> dict[str, str]:
    """Where migrations go, without the password (for logs)."""
    info = conninfo_to_dict(_libpq_url())
    return {k: str(info[k]) for k in ("host", "port", "dbname", "user") if info.get(k)}


def alembic_config() -> Config:
    return Config(str(BACKEND_DIR / "alembic.ini"))


def _current(script: ScriptDirectory) -> str | None:
    engine = create_engine(sqlalchemy_url(), poolclass=pool.NullPool)
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"version_table_schema": VERSION_SCHEMA})
        return ctx.get_current_revision()


def _supabase_cli_revision(script: ScriptDirectory) -> str | None:
    """Newest revision applied by the Supabase CLI, when Alembic has not run here yet."""
    with psycopg.connect(_libpq_url()) as conn:
        has_alembic, has_cli = conn.execute(
            "select to_regclass(%s) is not null, to_regclass(%s) is not null",
            (f"{VERSION_SCHEMA}.alembic_version", "supabase_migrations.schema_migrations"),
        ).fetchone()  # type: ignore[misc]
        if has_alembic or not has_cli:
            return None
        applied = [
            r[0]
            for r in conn.execute(
                "select version from supabase_migrations.schema_migrations order by version"
            ).fetchall()
        ]
    if not applied:
        return None
    known = {rev.revision for rev in script.walk_revisions()}
    unknown = [v for v in applied if v not in known]
    if unknown:
        raise SystemExit(f"Supabase CLI history has versions without a revision: {unknown}")
    return applied[-1]


def _pending(script: ScriptDirectory, current: str | None) -> list[str]:
    head = script.get_current_head()
    if current == head:
        return []
    revs = list(script.iterate_revisions(head, current or "base"))
    return [r.revision for r in reversed(revs)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="list pending revisions only")
    parser.add_argument("--check", action="store_true", help="exit 1 if revisions are pending")
    args = parser.parse_args(argv)
    configure_logging(
        os.environ.get("LOG_LEVEL", "INFO"),
        service="migrate",
        app_env=os.environ.get("APP_ENV", "local"),
    )
    mode = "check" if args.check else "dry_run" if args.dry_run else "upgrade"
    try:
        dest = target()
    except SystemExit as exc:
        logger.error("migrate failed", extra={"error": str(exc), "mode": mode})
        return 1
    try:
        return _run(args, mode, dest)
    except Exception as exc:
        logger.exception("migrate failed", extra={"target": dest, "mode": mode, "error": str(exc)})
        return 1


def _run(args: argparse.Namespace, mode: str, dest: dict[str, str]) -> int:
    cfg = alembic_config()
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    if len(heads) != 1:
        raise RuntimeError(f"expected one migration head, found {heads}")
    logger.info("migrate start", extra={"target": dest, "mode": mode, "head": heads[0]})

    baseline = _supabase_cli_revision(script)
    if baseline and not (args.dry_run or args.check):
        logger.info("adopting Supabase CLI history", extra={"stamp": baseline})
        command.stamp(cfg, baseline)
    current = _current(script) or baseline
    pending = _pending(script, current)
    logger.info(
        "migrate status",
        extra={"current": current or "empty", "head": heads[0], "pending": pending},
    )
    if not pending:
        logger.info("up to date, nothing to apply", extra={"target": dest, "current": current})
        return 0
    if args.check:
        return 1
    if args.dry_run:
        return 0
    command.upgrade(cfg, "head")
    now = _current(script)
    logger.info(
        "migrate done",
        extra={"target": dest, "applied": len(pending), "current": now, "head": heads[0]},
    )
    return 0 if now == heads[0] else 1


if __name__ == "__main__":
    sys.exit(main())
