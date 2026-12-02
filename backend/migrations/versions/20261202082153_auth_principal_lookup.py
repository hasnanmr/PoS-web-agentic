"""Backend resolves tenant and role by user id (on-prem DB); drop the Supabase access token hook.

Revision ID: 20261202082153
Revises: 20261201120000
"""

from migrations.sqlfile import run_sql

revision = "20261202082153"
down_revision = "20261201120000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql(revision)


def downgrade() -> None:
    raise NotImplementedError("forward-only: add a new migration instead")
