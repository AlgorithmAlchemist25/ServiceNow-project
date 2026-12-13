"""Add idempotent submissions and revocable JWT sessions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_application_workflows"
down_revision = "0004_fail_closed_message_default"
branch_labels = None
depends_on = None


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    if op.get_context().as_sql:
        op.create_table(
            "ticket_submissions",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("idempotency_key", sa.String(length=128), nullable=False),
            sa.Column("original_concern", sa.Text(), nullable=False),
            sa.Column("clarification_answer", sa.Text(), nullable=True),
            sa.Column("analysis", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.ForeignKeyConstraint(["student_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("student_id", "idempotency_key", name="uq_submission_student_key"),
        )
        op.add_column("tickets", sa.Column("submission_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.create_foreign_key("fk_tickets_submission_id", "tickets", "ticket_submissions", ["submission_id"], ["id"])
        op.create_index("ix_tickets_submission_id", "tickets", ["submission_id"])
        op.create_table(
            "revoked_tokens",
            sa.Column("jti", sa.String(length=64), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("jti"),
        )
        op.create_index("ix_revoked_tokens_user_id", "revoked_tokens", ["user_id"])
        op.create_index("ix_revoked_tokens_expires_at", "revoked_tokens", ["expires_at"])
        return

    bind = op.get_bind()
    tables = _tables()
    if "ticket_submissions" not in tables:
        op.create_table(
            "ticket_submissions",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("idempotency_key", sa.String(length=128), nullable=False),
            sa.Column("original_concern", sa.Text(), nullable=False),
            sa.Column("clarification_answer", sa.Text(), nullable=True),
            sa.Column("analysis", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["student_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("student_id", "idempotency_key", name="uq_submission_student_key"),
        )
        op.create_index("ix_ticket_submissions_student_id", "ticket_submissions", ["student_id"])

    ticket_columns = {item["name"] for item in sa.inspect(bind).get_columns("tickets")}
    if "submission_id" not in ticket_columns:
        op.add_column("tickets", sa.Column("submission_id", postgresql.UUID(as_uuid=True), nullable=True))
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("tickets") as batch:
                batch.create_foreign_key("fk_tickets_submission_id", "ticket_submissions", ["submission_id"], ["id"])
        else:
            op.create_foreign_key("fk_tickets_submission_id", "tickets", "ticket_submissions", ["submission_id"], ["id"])
        op.create_index("ix_tickets_submission_id", "tickets", ["submission_id"])

    if "revoked_tokens" not in _tables():
        op.create_table(
            "revoked_tokens",
            sa.Column("jti", sa.String(length=64), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("jti"),
        )
        op.create_index("ix_revoked_tokens_user_id", "revoked_tokens", ["user_id"])
        op.create_index("ix_revoked_tokens_expires_at", "revoked_tokens", ["expires_at"])


def downgrade() -> None:
    raise RuntimeError(
        "This migration is intentionally irreversible. Dropping session revocations or "
        "submission audit records could restore access or lose audit data."
    )
