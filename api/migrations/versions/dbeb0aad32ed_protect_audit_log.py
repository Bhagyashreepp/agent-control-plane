"""protect audit log

Revision ID: dbeb0aad32ed
Revises: cf4c4da3ad90
"""

from alembic import op

revision = "dbeb0aad32ed"
down_revision = "cf4c4da3ad90"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE FUNCTION block_audit_mutation() RETURNS trigger AS $$
        BEGIN
          RAISE EXCEPTION 'audit_log is append-only';
        END;
        $$ LANGUAGE plpgsql;
        CREATE TRIGGER audit_log_append_only
        BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW EXECUTE FUNCTION block_audit_mutation();
        """
    )


def downgrade():
    op.execute("DROP TRIGGER audit_log_append_only ON audit_log")
    op.execute("DROP FUNCTION block_audit_mutation()")
