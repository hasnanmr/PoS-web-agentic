"""app.schema_revision(): the applied Alembic revision, for the /readyz migrations check.

Revision ID: 20261202095820
Revises: 20261202082153
"""

from migrations.sqlfile import run_sql

revision = "20261202095820"
down_revision = "20261202082153"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql(revision)


def downgrade() -> None:
    raise NotImplementedError("forward-only: add a new migration instead")
