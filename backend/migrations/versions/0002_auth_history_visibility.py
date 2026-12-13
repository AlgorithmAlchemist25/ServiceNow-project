"""Add nullable password hash and private ticket-history notes."""
import sqlalchemy as sa
from alembic import op

revision = "0002_auth_history_visibility"
down_revision = "0001_safe_schema_baseline"
branch_labels = None
depends_on = None


def _columns(table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}


def upgrade() -> None:
    # Offline SQL generation represents a fresh database; revision 0001 already
    # includes these columns. Existing databases must use online Alembic mode.
    if op.get_context().as_sql:
        return

    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "users" not in tables or "ticket_history" not in tables:
        raise RuntimeError("Required UniGuide tables are missing after the schema baseline.")

    if "password_hash" not in _columns("users"):
        op.add_column("users", sa.Column("password_hash", sa.String(), nullable=True))
    added_internal_column = "is_internal" not in _columns("ticket_history")
    if added_internal_column:
        op.add_column(
            "ticket_history",
            sa.Column("is_internal", sa.Boolean(), server_default=sa.true(), nullable=False),
        )

    # Newly added flags default private; identify public student-authored history
    # only when the actor can be positively resolved to a STUDENT account.
    if added_internal_column:
        op.execute(
            "UPDATE ticket_history SET is_internal = FALSE "
            "WHERE actor_user_id IN (SELECT id FROM users WHERE UPPER(role) = 'STUDENT')"
        )
    # Staff/admin, null, and unknown actors are always private. On databases that
    # already had the flag, explicitly public student rows are left unchanged.
    op.execute(
        "UPDATE ticket_history SET is_internal = TRUE "
        "WHERE actor_user_id IS NULL OR actor_user_id NOT IN "
        "(SELECT id FROM users WHERE UPPER(role) = 'STUDENT')"
    )


def downgrade() -> None:
    raise RuntimeError(
        "This migration is intentionally irreversible because dropping columns can lose data. "
        "Restore from a reviewed backup and perform any rollback manually."
    )
