"""Read-only compatibility checks for the fixed schema baseline."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.engine import Connection


# Required columns from the fixed root snapshot. Only columns introduced by later
# UniGuide revisions are optional for an unversioned legacy schema.
BASELINE_COLUMNS: dict[str, set[str]] = {
    "concern_categories": {"id", "code", "label", "description", "is_active"},
    "departments": {"id", "name", "contact_details", "office_hours", "is_active"},
    "users": {"id", "email", "full_name", "university_identifier", "role", "is_active"},
    "routing_rules": {"id", "category_id", "department_id", "priority_policy", "escalation_config", "is_active"},
    "staff_profiles": {"id", "user_id", "department_id", "permissions", "is_available"},
    "tickets": {
        "id", "ticket_number", "student_id", "category_id", "description",
        "department_id", "assigned_staff_id", "parent_ticket_id", "priority",
        "status", "ai_confidence", "created_at", "updated_at",
    },
    "attachments": {
        "id", "ticket_id", "uploaded_by", "storage_path", "file_name",
        "file_type", "file_size", "created_at",
    },
    "feedback": {"id", "ticket_id", "rating", "feedback_text", "submitted_at"},
    "ticket_history": {
        "id", "ticket_id", "actor_user_id", "previous_state", "new_state", "note", "created_at",
    },
    "ticket_messages": {"id", "ticket_id", "sender_id", "message", "is_internal", "created_at"},
}

PRIMARY_KEYS = {table: "id" for table in BASELINE_COLUMNS}
REQUIRED_UNIQUE = {
    "concern_categories": {frozenset({"code"})},
    "departments": {frozenset({"name"})},
    "users": {frozenset({"email"}), frozenset({"university_identifier"})},
    "tickets": {frozenset({"ticket_number"})},
    "staff_profiles": {frozenset({"user_id"})},
    "feedback": {frozenset({"ticket_id"})},
}

REQUIRED_NON_NULL = {
    "concern_categories": {"code", "label", "is_active"},
    "departments": {"name", "is_active"},
    "users": {"email", "full_name", "role", "is_active"},
    "routing_rules": {"category_id", "department_id", "priority_policy", "is_active"},
    "staff_profiles": {"user_id", "department_id", "is_available"},
    "tickets": {
        "ticket_number", "student_id", "category_id", "description", "priority",
        "status", "created_at", "updated_at",
    },
    "attachments": {
        "ticket_id", "uploaded_by", "storage_path", "file_name", "file_type",
        "file_size", "created_at",
    },
    "feedback": {"ticket_id", "submitted_at"},
    "ticket_history": {"ticket_id", "new_state", "created_at"},
    "ticket_messages": {"ticket_id", "sender_id", "message", "is_internal", "created_at"},
}

EXPECTED_TYPES = {
    "concern_categories": {"id": "integer", "code": "string", "label": "string", "description": "string", "is_active": "boolean"},
    "departments": {"id": "integer", "name": "string", "contact_details": "string", "office_hours": "string", "is_active": "boolean"},
    "users": {"id": "uuid", "email": "string", "full_name": "string", "university_identifier": "string", "role": "string", "password_hash": "string", "is_active": "boolean", "is_identity_verified": "boolean"},
    "routing_rules": {"id": "integer", "category_id": "integer", "department_id": "integer", "priority_policy": "string", "escalation_config": "json", "is_active": "boolean"},
    "staff_profiles": {"id": "integer", "user_id": "uuid", "department_id": "integer", "permissions": "json", "is_available": "boolean"},
    "tickets": {"id": "uuid", "ticket_number": "string", "student_id": "uuid", "category_id": "integer", "description": "string", "department_id": "integer", "assigned_staff_id": "integer", "parent_ticket_id": "uuid", "priority": "string", "status": "string", "ai_confidence": "float", "created_at": "datetime", "updated_at": "datetime"},
    "attachments": {"id": "integer", "ticket_id": "uuid", "uploaded_by": "uuid", "storage_path": "string", "file_name": "string", "file_type": "string", "file_size": "integer", "created_at": "datetime"},
    "feedback": {"id": "integer", "ticket_id": "uuid", "rating": "integer", "feedback_text": "string", "submitted_at": "datetime"},
    "ticket_history": {"id": "integer", "ticket_id": "uuid", "actor_user_id": "uuid", "previous_state": "string", "new_state": "string", "note": "string", "is_internal": "boolean", "created_at": "datetime"},
    "ticket_messages": {"id": "integer", "ticket_id": "uuid", "sender_id": "uuid", "message": "string", "is_internal": "boolean", "created_at": "datetime"},
}

EXPECTED_FOREIGN_KEYS = {
    "routing_rules": {("category_id", "concern_categories", "id"), ("department_id", "departments", "id")},
    "staff_profiles": {("user_id", "users", "id"), ("department_id", "departments", "id")},
    "tickets": {("student_id", "users", "id"), ("category_id", "concern_categories", "id"), ("department_id", "departments", "id"), ("assigned_staff_id", "staff_profiles", "id"), ("parent_ticket_id", "tickets", "id")},
    "attachments": {("ticket_id", "tickets", "id"), ("uploaded_by", "users", "id")},
    "feedback": {("ticket_id", "tickets", "id")},
    "ticket_history": {("ticket_id", "tickets", "id"), ("actor_user_id", "users", "id")},
    "ticket_messages": {("ticket_id", "tickets", "id"), ("sender_id", "users", "id")},
}


def _type_family(column_type) -> str:
    try:
        python_type = column_type.python_type
    except (AttributeError, NotImplementedError):
        python_type = None
    if python_type is UUID:
        return "uuid"
    if python_type is bool:
        return "boolean"
    if python_type is int:
        return "integer"
    if python_type is float:
        return "float"
    if python_type is Decimal:
        return "numeric"
    if python_type is datetime:
        return "datetime"
    if python_type is dict or isinstance(column_type, sa.JSON):
        return "json"
    if isinstance(column_type, sa.String):
        return "string"
    return "unknown"


def validate_baseline_shape(connection: Connection, *, require_all_tables: bool) -> None:
    """Reject partial/divergent shapes before migrations can create or mark anything."""
    inspector = inspect(connection)
    tables = set(inspector.get_table_names()) - {"alembic_version"}
    if require_all_tables:
        missing_tables = sorted(set(BASELINE_COLUMNS) - tables)
        if missing_tables:
            raise RuntimeError(
                "Database has an Alembic revision but is missing baseline tables: "
                + ", ".join(missing_tables)
                + ". No migration was run."
            )

    errors: list[str] = []
    for table in sorted(tables.intersection(BASELINE_COLUMNS)):
        column_items = {item["name"]: item for item in inspector.get_columns(table)}
        columns = set(column_items)
        expected = BASELINE_COLUMNS[table]
        # These columns are added by later revisions and may be absent before them.
        if table == "users":
            expected = expected - {"password_hash", "is_identity_verified"}
        if table == "ticket_history":
            expected = expected - {"is_internal"}
        missing = sorted(expected - columns)
        if missing:
            errors.append(f"{table} is missing columns: {', '.join(missing)}")
            continue
        for name in sorted(columns.intersection(EXPECTED_TYPES[table])):
            actual_family = _type_family(column_items[name]["type"])
            expected_family = EXPECTED_TYPES[table][name]
            allowed_families = {expected_family}
            # SQLite stores SQLAlchemy UUID columns as CHAR(32); PostgreSQL must
            # retain its native UUID type in a production schema.
            if expected_family == "uuid" and connection.dialect.name == "sqlite":
                # SQLite reflects SQLAlchemy's UUID type as either CHAR or NUMERIC
                # depending on the SQLite/SQLAlchemy version; PostgreSQL remains strict.
                allowed_families.update({"string", "numeric"})
            if actual_family not in allowed_families:
                errors.append(
                    f"{table}.{name} has incompatible type family {actual_family}; "
                    f"expected {expected_family}"
                )
        nullable_errors = sorted(
            name for name in REQUIRED_NON_NULL[table]
            if name in column_items and column_items[name]["nullable"]
        )
        if nullable_errors:
            errors.append(f"{table} has nullable required columns: {', '.join(nullable_errors)}")
        primary_key = inspector.get_pk_constraint(table).get("constrained_columns") or []
        expected_pk = PRIMARY_KEYS[table]
        if primary_key != [expected_pk]:
            errors.append(
                f"{table} has primary key {primary_key!r}; expected [{expected_pk!r}]"
            )
        actual_unique = {
            frozenset(item.get("column_names") or [])
            for item in inspector.get_unique_constraints(table)
        }
        actual_unique.update(
            frozenset(item.get("column_names") or [])
            for item in inspector.get_indexes(table)
            if item.get("unique")
        )
        for unique_columns in REQUIRED_UNIQUE.get(table, set()):
            if unique_columns not in actual_unique:
                errors.append(
                    f"{table} is missing its unique constraint on "
                    + ", ".join(sorted(unique_columns))
                )
        actual_foreign_keys = {
            (
                (item.get("constrained_columns") or [None])[0],
                item.get("referred_table"),
                (item.get("referred_columns") or [None])[0],
            )
            for item in inspector.get_foreign_keys(table)
            if len(item.get("constrained_columns") or []) == 1
            and len(item.get("referred_columns") or []) == 1
        }
        for foreign_key in EXPECTED_FOREIGN_KEYS.get(table, set()):
            if foreign_key not in actual_foreign_keys:
                errors.append(
                    f"{table} is missing foreign key {foreign_key[0]} -> "
                    f"{foreign_key[1]}.{foreign_key[2]}"
                )

    if errors:
        raise RuntimeError(
            "Database schema does not match the UniGuide baseline; no migration was run. "
            + "; ".join(errors)
            + ". Review the live schema and create a reviewed bridge migration; do not stamp it."
        )


REVISION_COLUMNS: dict[str, dict[str, set[str]]] = {
    "0002_auth_history_visibility": {
        "users": {"password_hash"},
        "ticket_history": {"is_internal"},
    },
    "0003_student_identity_verification": {
        "users": {"password_hash", "is_identity_verified"},
        "ticket_history": {"is_internal"},
    },
    "0004_fail_closed_message_default": {
        "users": {"password_hash", "is_identity_verified"},
        "ticket_history": {"is_internal"},
        "ticket_messages": {"is_internal"},
    },
    "0005_application_workflows": {
        "users": {"password_hash", "is_identity_verified"},
        "tickets": {"submission_id"},
        "ticket_history": {"is_internal"},
        "ticket_messages": {"is_internal"},
    },
}


def validate_recorded_revision_shape(connection: Connection, revision: str) -> None:
    """Require the columns/default promised by a recorded local revision."""
    validate_baseline_shape(connection, require_all_tables=True)
    inspector = inspect(connection)
    missing: list[str] = []
    column_maps: dict[str, dict[str, dict]] = {}
    for table, expected_columns in REVISION_COLUMNS.get(revision, {}).items():
        columns = {item["name"]: item for item in inspector.get_columns(table)}
        column_maps[table] = columns
        absent = sorted(expected_columns - columns.keys())
        if absent:
            missing.append(f"{table}: {', '.join(absent)}")

    if revision in {"0003_student_identity_verification", "0004_fail_closed_message_default"}:
        identity_column = column_maps.get("users", {}).get("is_identity_verified")
        if identity_column is None:
            missing.append("users.is_identity_verified is missing")
        else:
            identity_default = str(identity_column.get("default") or "").lower().strip().strip("()").strip("'\"")
            if identity_default not in {"false", "0"} or identity_column["nullable"]:
                missing.append("users.is_identity_verified lacks a non-null false server default")

    if revision == "0004_fail_closed_message_default":
        for table in ("ticket_history", "ticket_messages"):
            visibility_column = column_maps.get(table, {}).get("is_internal")
            if visibility_column is None:
                missing.append(f"{table}.is_internal is missing")
                continue
            default = str(visibility_column.get("default") or "").lower().strip().strip("()").strip("'\"")
            if default not in {"true", "1"} or visibility_column["nullable"]:
                missing.append(f"{table}.is_internal lacks a non-null private server default")

    if revision == "0005_application_workflows":
        tables = set(inspector.get_table_names())
        for table, expected in {
            "ticket_submissions": {"id", "student_id", "idempotency_key", "original_concern", "clarification_answer", "analysis", "created_at"},
            "revoked_tokens": {"jti", "user_id", "expires_at", "revoked_at"},
        }.items():
            if table not in tables:
                missing.append(f"{table} table is missing")
            else:
                present = {item["name"] for item in inspector.get_columns(table)}
                absent = sorted(expected - present)
                if absent:
                    missing.append(f"{table}: {', '.join(absent)}")

    if missing:
        raise RuntimeError(
            f"Database schema diverges from recorded Alembic revision {revision}: "
            + "; ".join(missing)
            + ". No migration was run. Restore the expected schema or create a reviewed bridge."
        )
