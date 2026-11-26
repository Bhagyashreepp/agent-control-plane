"""add approval call payload

Revision ID: 4fb39f12bcbd
Revises: dbeb0aad32ed
"""

import sqlalchemy as sa
from alembic import op

revision = "4fb39f12bcbd"
down_revision = "dbeb0aad32ed"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("approvals", sa.Column("tool_id", sa.String(length=36), nullable=False))
    op.add_column(
        "approvals",
        sa.Column("request_payload", sa.Text(), server_default="{}", nullable=False),
    )
    op.create_index(op.f("ix_approvals_tool_id"), "approvals", ["tool_id"], unique=False)
    op.create_foreign_key("fk_approvals_tool_id", "approvals", "tools", ["tool_id"], ["id"])


def downgrade():
    op.drop_constraint("fk_approvals_tool_id", "approvals", type_="foreignkey")
    op.drop_index(op.f("ix_approvals_tool_id"), table_name="approvals")
    op.drop_column("approvals", "request_payload")
    op.drop_column("approvals", "tool_id")
