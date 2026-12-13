"""Trusted CLI utility to provision STAFF or ADMIN accounts with Argon2 password hashes.

Staff and Admin accounts must never be self-registered via public HTTP signup.
"""

from __future__ import annotations

import argparse
from getpass import GetPassWarning, getpass
import sys
import warnings
from typing import Optional

from sqlalchemy import func

from app.core.security import hash_password
from app.database import SessionLocal
from app.models import Department, StaffProfile, User


class _NoEchoArgumentParser(argparse.ArgumentParser):
    """Avoid echoing unknown argument values that could contain a password."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: error: invalid command-line arguments.\n")


def _safe_error(parser: argparse.ArgumentParser, message: str) -> None:
    parser.print_usage(sys.stderr)
    parser.exit(2, f"{parser.prog}: error: {message}\n")


def provision_privileged_user(
    email: str,
    full_name: str,
    password: str,
    role: str,
    department_name: Optional[str] = None,
    university_identifier: Optional[str] = None,
) -> User:
    """Create or update a STAFF or ADMIN user via a trusted administrative process."""
    role_upper = role.strip().upper()
    if role_upper not in {"STAFF", "ADMIN"}:
        raise ValueError("Trusted provisioning only creates STAFF or ADMIN accounts.")

    db = SessionLocal()
    try:
        dept = None
        if role_upper == "STAFF":
            if not department_name:
                raise ValueError("department_name is required when provisioning a STAFF user.")
            dept = db.query(Department).filter(Department.name == department_name).first()
            if dept is None:
                raise ValueError(f"Department '{department_name}' does not exist.")

        norm_email = email.strip().lower()
        user = db.query(User).filter(func.lower(User.email) == norm_email).first()
        if user is None:
            user = User(
                email=norm_email,
                full_name=full_name.strip(),
                university_identifier=university_identifier.strip() if university_identifier else None,
                role=role_upper,
                password_hash=hash_password(password),
                is_active=True,
            )
            db.add(user)
            db.flush()
        else:
            user.role = role_upper
            user.full_name = full_name.strip()
            user.password_hash = hash_password(password)
            user.is_active = True

        if role_upper == "STAFF" and dept is not None:
            profile = db.query(StaffProfile).filter(StaffProfile.user_id == user.id).first()
            if profile is None:
                profile = StaffProfile(
                    user_id=user.id,
                    department_id=dept.id,
                    is_available=True,
                )
                db.add(profile)
            else:
                profile.department_id = dept.id

        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> None:
    parser = _NoEchoArgumentParser(description="Provision a STAFF or ADMIN UniGuide user.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--role", required=True, choices=["STAFF", "ADMIN"])
    parser.add_argument("--department", default=None, help="Required for STAFF accounts.")
    parser.add_argument("--university-id", default=None)
    raw_args = sys.argv[1:]
    if any(arg == "--password" or arg.startswith("--password=") or arg == "-p" or arg.startswith("-p") for arg in raw_args):
        _safe_error(parser, "password arguments are not accepted; use secure interactive entry.")
    args = parser.parse_args()
    if not sys.stdin.isatty():
        _safe_error(parser, "secure password entry requires an interactive terminal.")
    try:
        # getpass can warn and fall back to echoed input when it cannot disable
        # terminal echo. Treat that warning as a hard failure.
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("Password: ")
            confirmation = getpass("Confirm password: ")
    except (GetPassWarning, OSError) as exc:
        _safe_error(parser, "secure password entry is unavailable; no account was provisioned.")
    if not password or password != confirmation:
        _safe_error(parser, "passwords must be non-empty and match.")

    created = provision_privileged_user(
        email=args.email,
        full_name=args.full_name,
        password=password,
        role=args.role,
        department_name=args.department,
        university_identifier=args.university_id,
    )
    print(f"Provisioned {created.role} user {created.email} (id={created.id})")


if __name__ == "__main__":
    main()
