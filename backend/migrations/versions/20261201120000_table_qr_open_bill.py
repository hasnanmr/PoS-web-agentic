"""Table QR orders on the open bill: outlets.table_qr_mode, order status pending_acceptance.

Revision ID: 20261201120000
Revises: 20261122120000
"""

from migrations.sqlfile import run_sql

revision = "20261201120000"
down_revision = "20261122120000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_sql(revision)


def downgrade() -> None:
    raise NotImplementedError("forward-only: add a new migration instead")
