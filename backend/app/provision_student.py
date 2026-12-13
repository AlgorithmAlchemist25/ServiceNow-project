"""Create a test-only verified STUDENT on an existing local development SQLite DB.

This command is not university identity verification. It is deliberately limited
to APP_ENV=development and file-backed SQLite, and never updates an existing user.
"""

from __future__ import annotations

import argparse
import os
import sys
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import make_url

from app.core.config import BACKEND_DIR
from app.core.security import hash_password

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


class StudentProvisioningError(ValueError):
    """Raised when local student provisioning is not safely configured."""


class _SafeArgumentParser(argparse.ArgumentParser):
    """Avoid printing unknown CLI values that might contain credentials."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: error: invalid command-line arguments.\n")


def validate_development_target(app_env: str | None, database_url: str | None) -> Path:
    """Require explicit development mode and an existing file-backed SQLite DB."""
    if (app_env or "").strip().lower() != "development":
        raise StudentProvisioningError(
            "Student test provisioning is available only when APP_ENV=development."
        )
    if not database_url:
        raise StudentProvisioningError("DATABASE_URL must point to an existing local SQLite database.")

    try:
        parsed = make_url(database_url)
    except Exception as exc:
        raise StudentProvisioningError("DATABASE_URL must point to an existing local SQLite database.") from exc

    if parsed.get_backend_name() != "sqlite" or not parsed.database or parsed.database == ":memory:":
        raise StudentProvisioningError("Student test provisioning requires file-backed SQLite; no other database is allowed.")
    if parsed.query.get("mode") == "memory":
        raise StudentProvisioningError("Student test provisioning requires an existing file-backed SQLite database.")

    database_path = Path(parsed.database)
    if not database_path.is_absolute():
        database_path = Path.cwd() / database_path
    if not database_path.is_file():
        raise StudentProvisioningError(
            "The SQLite database file must already exist; this command will not create or initialize a database."
        )
    return database_path.resolve()


def provision_local_student(
    db: Session,
    *,
    email: str,
    full_name: str,
    university_identifier: str,
    password: str,
    app_env: str | None = None,
):
    """Add a test-only verified student without modifying an existing account."""
    if (app_env or "").strip().lower() != "development":
        raise StudentProvisioningError(
            "Student test provisioning is available only when APP_ENV=development."
        )

    from app.models import User

    normalized_email = email.strip().lower()
    normalized_name = full_name.strip()
    normalized_identifier = university_identifier.strip()
    if "@" not in normalized_email or len(normalized_email) > 255:
        raise StudentProvisioningError("A valid email address is required.")
    if len(normalized_name) < 2 or len(normalized_name) > 150:
        raise StudentProvisioningError("Full name must contain 2 to 150 characters.")
    if len(normalized_identifier) < 2 or len(normalized_identifier) > 64:
        raise StudentProvisioningError("University identifier must contain 2 to 64 characters.")
    if len(password) < 8 or len(password) > 128:
        raise StudentProvisioningError("Password must contain 8 to 128 characters.")

    duplicate = db.query(User.id).filter(
        or_(
            func.lower(User.email) == normalized_email,
            func.lower(User.university_identifier) == normalized_identifier.lower(),
        )
    ).first()
    if duplicate is not None:
        raise StudentProvisioningError(
            "Email or university identifier already exists; existing accounts are never updated."
        )

    student = User(
        email=normalized_email,
        full_name=normalized_name,
        university_identifier=normalized_identifier,
        role="STUDENT",
        password_hash=hash_password(password),
        is_active=True,
        # TEST-ONLY: this is not university verification and is only enabled by
        # the local development CLI after its environment and SQLite checks.
        is_identity_verified=True,
    )
    try:
        db.add(student)
        db.commit()
        db.refresh(student)
    except IntegrityError as exc:
        db.rollback()
        raise StudentProvisioningError(
            "Email or university identifier already exists; existing accounts are never updated."
        ) from exc
    except Exception:
        db.rollback()
        raise
    return student


def main() -> None:
    parser = _SafeArgumentParser(
        description="Create a test-only verified student in an existing local development SQLite database."
    )
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--university-id", required=True)
    raw_args = sys.argv[1:]
    if any(
        arg == "--password" or arg.startswith("--password=") or arg == "-p" or arg.startswith("-p")
        for arg in raw_args
    ):
        parser.error("password arguments are not accepted")
    args = parser.parse_args()

    try:
        database_path = validate_development_target(
            os.getenv("APP_ENV"), os.getenv("DATABASE_URL")
        )
    except StudentProvisioningError as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")

    if not sys.stdin.isatty():
        parser.exit(2, f"{parser.prog}: secure password entry requires an interactive terminal.\n")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("Test student password: ")
            confirmation = getpass("Confirm password: ")
    except (GetPassWarning, OSError):
        parser.exit(2, f"{parser.prog}: secure password entry unavailable; no account was created.\n")

    if not password or password != confirmation:
        parser.exit(2, f"{parser.prog}: passwords must be non-empty and match.\n")

    # Import the database only after the development and SQLite checks pass.
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        student = provision_local_student(
            db,
            email=args.email,
            full_name=args.full_name,
            university_identifier=args.university_id,
            password=password,
            app_env=os.getenv("APP_ENV"),
        )
    except StudentProvisioningError as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
    finally:
        db.close()

    print(
        "Created TEST-ONLY verified development student "
        f"{student.email} in {database_path}. This is not university identity verification."
    )


if __name__ == "__main__":
    main()
