"""Require individually verified university identity for student access."""

import sqlalchemy as sa
from alembic import op

revision = "0003_student_identity_verification"
down_revision = "0002_auth_history_visibility"
branch_labels = None
depends_on = None


def _verification_column() -> dict:
    return next(
        item for item in sa.inspect(op.get_bind()).get_columns("users")
        if item["name"] == "is_identity_verified"
    )


def _has_unverified_default() -> bool:
    default = str(_verification_column().get("default") or "")
    default = default.lower().strip().strip("()").strip("'\"")
    return default in {"false", "0"}


def _enforce_unverified_default() -> None:
    column = _verification_column()
    if _has_unverified_default() and not column["nullable"]:
        return

    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("users") as batch:
            batch.alter_column(
                "is_identity_verified",
                existing_type=sa.Boolean(),
                existing_nullable=column["nullable"],
                nullable=False,
                server_default=sa.false(),
            )
    else:
        op.alter_column(
            "users",
            "is_identity_verified",
            existing_type=sa.Boolean(),
            existing_nullable=column["nullable"],
            nullable=False,
            server_default=sa.false(),
        )


def upgrade() -> None:
    if op.get_context().as_sql:
        # Offline output includes the additive column for a fresh schema.
        op.add_column(
            "users",
            sa.Column("is_identity_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        )
        return

    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "users" not in tables:
        raise RuntimeError("Required users table is missing; refusing identity migration.")
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("users")}
    if "is_identity_verified" not in columns:
        # Existing students remain unverified until individually checked by the university.
        op.add_column(
            "users",
            sa.Column("is_identity_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        )

    # A pre-existing nullable flag is ambiguous; treat NULL as unverified.
    op.execute("UPDATE users SET is_identity_verified = FALSE WHERE is_identity_verified IS NULL")
    _enforce_unverified_default()


def downgrade() -> None:
    raise RuntimeError(
        "This migration is intentionally irreversible. Removing identity verification could "
        "restore access to unverified student accounts; review a backup and perform a controlled rollback."
    )
