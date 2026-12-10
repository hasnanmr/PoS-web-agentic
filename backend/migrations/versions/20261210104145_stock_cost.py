"""Stock cost (harga pokok): moving average, unit cost on movements, owner cost changes (T-156).

Revision ID: 20261210104145
Revises: 20261202120000
"""

from migrations.sqlfile import run_sql

revision = "20261210104145"
down_revision = "20261202120000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql(revision)


def downgrade() -> None:
    raise NotImplementedError("forward-only: add a new migration instead")
