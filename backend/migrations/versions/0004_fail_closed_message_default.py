"""Fail closed for historical internal notes and omitted staff-message visibility."""

import sqlalchemy as sa
from alembic import op

revision = "0004_fail_closed_message_default"
down_revision = "0003_student_identity_verification"
branch_labels = None
depends_on = None


def _visibility_column(table_name: str) -> dict:
    return next(
        item for item in sa.inspect(op.get_bind()).get_columns(table_name)
        if item["name"] == "is_internal"
    )


def _has_private_default(table_name: str) -> bool:
    default = str(_visibility_column(table_name).get("default") or "")
    default = default.lower().strip().strip("()").strip("'\"")
    return default in {"true", "1"}


def _enforce_private_default(table_name: str) -> None:
    column = _visibility_column(table_name)
    if _has_private_default(table_name) and not column["nullable"]:
        return

    alter = op.batch_alter_table if op.get_bind().dialect.name == "sqlite" else None
    if alter is not None:
        with alter(table_name) as batch:
            batch.alter_column(
                "is_internal",
                existing_type=sa.Boolean(),
                existing_nullable=column["nullable"],
                nullable=False,
                server_default=sa.true(),
            )
    else:
        op.alter_column(
            table_name,
            "is_internal",
            existing_type=sa.Boolean(),
            existing_nullable=column["nullable"],
            nullable=False,
            server_default=sa.true(),
        )


def upgrade() -> None:
    if op.get_context().as_sql:
        return
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    required = {"users", "ticket_history", "ticket_messages"}
    if not required <= tables:
        raise RuntimeError("Required note visibility tables are missing; refusing migration.")
    for table_name in ("ticket_history", "ticket_messages"):
        columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns(table_name)}
        if "is_internal" not in columns:
            raise RuntimeError(f"Required {table_name}.is_internal column is missing.")

    # Retain explicitly public student content. Make privileged and unresolvable
    # legacy actors private, including rows left by an earlier Phase 1 migration.
    op.execute(
        "UPDATE ticket_history SET is_internal = TRUE "
        "WHERE is_internal IS NULL OR actor_user_id IS NULL OR actor_user_id NOT IN "
        "(SELECT id FROM users WHERE UPPER(role) = 'STUDENT')"
    )
    op.execute(
        "UPDATE ticket_messages SET is_internal = TRUE "
        "WHERE is_internal IS NULL OR sender_id IS NULL OR sender_id NOT IN "
        "(SELECT id FROM users WHERE UPPER(role) = 'STUDENT')"
    )

    # Database-level defaults protect inserts from workers or scripts that omit
    # the visibility field; batch mode preserves existing SQLite rows.
    _enforce_private_default("ticket_history")
    _enforce_private_default("ticket_messages")


def downgrade() -> None:
    raise RuntimeError(
        "This migration is intentionally irreversible because restoring public defaults or "
        "visibility for ambiguous historical notes could expose private content."
    )
