"""Is the database at the migration head this code was built with? (/readyz, ADR 0002)

Migrations run before a deploy (Railway pre-deploy). If they did not run, the new code would
serve on an old schema; /readyz then reports `migrations: behind` and answers 503, so the
CI smoke test fails and the deploy is rolled back.

- `ok`: the database is at this code's head.
- `ahead`: the database has a revision this code does not know. Normal for the previous
  deployment while a newer one rolls out, or after a rollback (migrations are additive).
- `behind`: the database is at an older revision, or has none (never migrated).
- `unknown`: this image has no migrations directory (not a production image).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import psycopg

BACKEND_DIR = Path(__file__).resolve().parents[1]


@dataclass(frozen=True, slots=True)
class SchemaStatus:
    status: str  # ok | ahead | behind | unknown
    database: str | None
    code: str | None

    @property
    def ready(self) -> bool:
        return self.status in {"ok", "ahead", "unknown"}


@lru_cache(maxsize=1)
def _known_revisions() -> tuple[str | None, frozenset[str]]:
    """(head, all revision ids) from the migrations shipped in this image."""
    ini = BACKEND_DIR / "alembic.ini"
    if not ini.exists():
        return None, frozenset()
    # Imported here: only needed when the image ships migrations.
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(Config(str(ini)))
    return script.get_current_head(), frozenset(r.revision for r in script.walk_revisions())


def classify(database_revision: str | None) -> SchemaStatus:
    head, known = _known_revisions()
    if head is None:
        return SchemaStatus("unknown", database_revision, None)
    if database_revision == head:
        status = "ok"
    elif database_revision is None or database_revision in known:
        status = "behind"
    else:
        status = "ahead"
    return SchemaStatus(status, database_revision, head)


async def database_revision(conn: psycopg.AsyncConnection) -> str | None:
    """Applied revision via app.schema_revision(); None if never migrated that far."""
    try:
        cur = await conn.execute("select app.schema_revision()")
        row = await cur.fetchone()
    except (psycopg.errors.UndefinedFunction, psycopg.errors.InvalidSchemaName):
        return None  # migrations from before this function, or none at all
    return None if row is None else row[0]
