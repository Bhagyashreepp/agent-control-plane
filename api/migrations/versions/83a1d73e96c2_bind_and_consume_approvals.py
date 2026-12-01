"""bind and consume approvals

Revision ID: 83a1d73e96c2
Revises: a86fbe2dc3e5
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "83a1d73e96c2"
down_revision: str | None = "a86fbe2dc3e5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("approvals", sa.Column("request_hash", sa.String(length=64), nullable=True))
    op.add_column("approvals", sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("approvals", "consumed_at")
    op.drop_column("approvals", "request_hash")
