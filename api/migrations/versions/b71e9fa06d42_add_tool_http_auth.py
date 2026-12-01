"""add tool HTTP authentication

Revision ID: b71e9fa06d42
Revises: 83a1d73e96c2
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b71e9fa06d42"
down_revision: str | None = "83a1d73e96c2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tool_versions",
        sa.Column("auth_type", sa.String(length=32), nullable=False, server_default="none"),
    )
    op.add_column(
        "tool_versions", sa.Column("credential_name", sa.String(length=128), nullable=True)
    )
    op.add_column("tool_versions", sa.Column("auth_header", sa.String(length=128), nullable=True))


def downgrade() -> None:
    op.drop_column("tool_versions", "auth_header")
    op.drop_column("tool_versions", "credential_name")
    op.drop_column("tool_versions", "auth_type")
