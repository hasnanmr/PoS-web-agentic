"""Prep items (bahan setengah jadi): stock_items.kind, batch recipes, productions (T-150).

Revision ID: 20261202120000
Revises: 20261202095820
"""

from migrations.sqlfile import run_sql

revision = "20261202120000"
down_revision = "20261202095820"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql(revision)


def downgrade() -> None:
    raise NotImplementedError("forward-only: add a new migration instead")
