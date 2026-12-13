from __future__ import annotations

import sqlite3
import sys
import warnings
from getpass import GetPassWarning
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config

from app import init_db, provision_staff
from app.core.rate_limit import validate_rate_limit_configuration
from app.core.config import positive_integer_setting

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _config(database_url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def _upgrade(database_url: str, monkeypatch: pytest.MonkeyPatch, revision: str = "head") -> None:
    monkeypatch.setenv("DATABASE_URL", database_url)
    command.upgrade(_config(database_url), revision)


def _make_signup(email: str = "new@uni.edu", university_id: str = "NEW-1") -> dict:
    return {
        "email": email,
        "full_name": "New Student",
        "university_identifier": university_id,
        "password": "StrongPass123!",
    }


def test_explicit_database_initializer_uses_alembic_head(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(init_db.command, "upgrade", lambda config, revision: calls.append((config, revision)))
    init_db.create_tables()
    assert len(calls) == 1
    assert calls[0][1] == "head"
    assert calls[0][0].get_main_option("sqlalchemy.url")


def test_alembic_upgrade_creates_fresh_schema(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "fresh.sqlite"
    _upgrade(f"sqlite:///{db_file.as_posix()}", monkeypatch)

    with sqlite3.connect(db_file) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        user_cols = {row[1]: row for row in conn.execute("PRAGMA table_info(users)")}
        history_cols = {row[1]: row for row in conn.execute("PRAGMA table_info(ticket_history)")}
        message_cols = {row[1]: row for row in conn.execute("PRAGMA table_info(ticket_messages)")}
        ticket_cols = {row[1]: row for row in conn.execute("PRAGMA table_info(tickets)")}
        revision = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]

    assert {"users", "ticket_history", "tickets", "departments"} <= tables
    assert user_cols["password_hash"][3] == 0
    assert user_cols["is_identity_verified"][3] == 1
    assert str(user_cols["is_identity_verified"][4]).strip("'()") in {"0", "false"}
    assert history_cols["is_internal"][3] == 1
    assert str(history_cols["is_internal"][4]).strip("'()") in {"1", "true"}
    assert str(message_cols["is_internal"][4]).strip("'()") in {"1", "true"}
    assert ticket_cols["submission_id"][3] == 0
    assert {"ticket_submissions", "revoked_tokens"} <= tables
    assert revision == "0005_application_workflows"


def test_unversioned_legacy_schema_is_preserved_and_ambiguous_notes_are_private(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "existing.sqlite"
    staff_id = "a" * 32
    student_id = "b" * 32
    ticket_id = "c" * 32
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "CREATE TABLE users (id CHAR(32) PRIMARY KEY, email VARCHAR NOT NULL UNIQUE, "
            "full_name VARCHAR NOT NULL, university_identifier VARCHAR UNIQUE, "
            "role VARCHAR NOT NULL, is_active BOOLEAN NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE ticket_history (id INTEGER PRIMARY KEY, ticket_id CHAR(32) NOT NULL, "
            "actor_user_id CHAR(32), previous_state VARCHAR, new_state VARCHAR NOT NULL, "
            "note TEXT, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
            "FOREIGN KEY(ticket_id) REFERENCES tickets(id), "
            "FOREIGN KEY(actor_user_id) REFERENCES users(id))"
        )
        conn.execute(
            "CREATE TABLE ticket_messages (id INTEGER PRIMARY KEY, ticket_id CHAR(32) NOT NULL, "
            "sender_id CHAR(32) NOT NULL, message TEXT NOT NULL, is_internal BOOLEAN NOT NULL, "
            "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
            "FOREIGN KEY(ticket_id) REFERENCES tickets(id), "
            "FOREIGN KEY(sender_id) REFERENCES users(id))"
        )
        conn.execute(
            "INSERT INTO users (id,email,full_name,role,is_active) VALUES "
            "(?,'staff@uni.edu','Staff','STAFF',1),(?,'student@uni.edu','Student','STUDENT',1)",
            (staff_id, student_id),
        )
        conn.execute(
            "INSERT INTO ticket_history (ticket_id,actor_user_id,previous_state,new_state,note) "
            "VALUES (?,?,'SUBMITTED','IN_PROGRESS','private legacy staff note'),"
            "(?,?,'','SUBMITTED','student-created ticket'),"
            "(?,NULL,'IN_PROGRESS','WAITING','ambiguous legacy note')",
            (ticket_id, staff_id, ticket_id, student_id, ticket_id),
        )
        conn.execute(
            "INSERT INTO ticket_messages (ticket_id,sender_id,message,is_internal) VALUES "
            "(?,?,'legacy internal message',1),(?,?,'legacy public message',0),"
            "(?,?,'legacy staff message with ambiguous visibility',0)",
            (ticket_id, staff_id, ticket_id, student_id, ticket_id, staff_id),
        )
        conn.commit()

    _upgrade(f"sqlite:///{db_file.as_posix()}", monkeypatch)

    with sqlite3.connect(db_file) as conn:
        users = conn.execute(
            "SELECT email,password_hash,is_identity_verified FROM users ORDER BY email"
        ).fetchall()
        history = conn.execute("SELECT note,is_internal FROM ticket_history ORDER BY id").fetchall()
        messages = conn.execute("SELECT message,is_internal FROM ticket_messages ORDER BY id").fetchall()
        message_columns = {row[1]: row for row in conn.execute("PRAGMA table_info(ticket_messages)")}
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    assert [row[0] for row in users] == ["staff@uni.edu", "student@uni.edu"]
    assert all(row[1] is None for row in users)
    assert all(row[2] == 0 for row in users)
    assert history == [
        ("private legacy staff note", 1),
        ("student-created ticket", 0),
        ("ambiguous legacy note", 1),
    ]
    assert messages == [
        ("legacy internal message", 1),
        ("legacy public message", 0),
        ("legacy staff message with ambiguous visibility", 1),
    ]
    assert str(message_columns["is_internal"][4]).strip("'()") in {"1", "true"}
    assert {"tickets", "departments", "routing_rules"} <= tables


def test_incompatible_existing_column_type_is_rejected_before_any_ddl(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "wrong_type.sqlite"
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "CREATE TABLE users (id CHAR(32) PRIMARY KEY, email INTEGER NOT NULL UNIQUE, "
            "full_name VARCHAR NOT NULL, university_identifier VARCHAR UNIQUE, "
            "role VARCHAR NOT NULL, is_active BOOLEAN NOT NULL)"
        )
        conn.commit()
    with pytest.raises(RuntimeError, match="users.email has incompatible type family"):
        _upgrade(f"sqlite:///{db_file.as_posix()}", monkeypatch)
    with sqlite3.connect(db_file) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {"users"}


def test_database_at_a_known_prior_revision_can_upgrade_normally(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "known_revision.sqlite"
    url = f"sqlite:///{db_file.as_posix()}"
    _upgrade(url, monkeypatch, "0001_safe_schema_baseline")
    with sqlite3.connect(db_file) as conn:
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "0001_safe_schema_baseline"

    _upgrade(url, monkeypatch, "head")
    with sqlite3.connect(db_file) as conn:
        assert conn.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "0005_application_workflows"
        assert "is_identity_verified" in {row[1] for row in conn.execute("PRAGMA table_info(users)")}


def test_known_prior_revision_with_missing_revision_column_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "divergent_revision.sqlite"
    url = f"sqlite:///{db_file.as_posix()}"
    _upgrade(url, monkeypatch, "0003_student_identity_verification")
    with sqlite3.connect(db_file) as conn:
        conn.execute("ALTER TABLE users DROP COLUMN is_identity_verified")
        conn.commit()

    with pytest.raises(RuntimeError, match="diverges from recorded Alembic revision 0003"):
        _upgrade(url, monkeypatch, "head")
    with sqlite3.connect(db_file) as conn:
        revision = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    assert revision == "0003_student_identity_verification"
    assert "is_identity_verified" not in columns


def test_unknown_prior_alembic_revision_is_rejected_without_stamping_or_ddl(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "unknown_revision.sqlite"
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version VALUES ('legacy_deployed_revision')")
        conn.commit()

    with pytest.raises(RuntimeError, match="not present in this checkout"):
        _upgrade(f"sqlite:///{db_file.as_posix()}", monkeypatch)

    with sqlite3.connect(db_file) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        revision = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    assert tables == {"alembic_version"}
    assert revision == "legacy_deployed_revision"


def test_partially_divergent_existing_schema_is_rejected_before_any_ddl(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "divergent.sqlite"
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "CREATE TABLE users (id CHAR(32) PRIMARY KEY, email VARCHAR NOT NULL UNIQUE, "
            "role VARCHAR NOT NULL, is_active BOOLEAN NOT NULL)"
        )
        conn.execute("INSERT INTO users VALUES ('a','student@uni.edu','STUDENT',1)")
        conn.commit()

    with pytest.raises(RuntimeError, match="users is missing columns: full_name"):
        _upgrade(f"sqlite:///{db_file.as_posix()}", monkeypatch)

    with sqlite3.connect(db_file) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        row = conn.execute("SELECT email FROM users").fetchone()
    assert tables == {"users"}
    assert row == ("student@uni.edu",)


def test_signup_and_login_limits_return_429_and_are_independent(client) -> None:
    for index in range(3):
        response = client.post(
            "/api/auth/signup",
            json=_make_signup(f"limited-{index}@uni.edu", f"LIMIT-{index}"),
        )
        assert response.status_code == 503
    blocked_signup = client.post("/api/auth/signup", json=_make_signup("limited-4@uni.edu", "LIMIT-4"))
    assert blocked_signup.status_code == 429

    for _ in range(6):
        response = client.post(
            "/api/auth/login",
            json={"identifier": "unknown@uni.edu", "password": "WrongPass123!"},
        )
        assert response.status_code == 401
    blocked_login = client.post(
        "/api/auth/login",
        json={"identifier": "unknown@uni.edu", "password": "WrongPass123!"},
    )
    assert blocked_login.status_code == 429


def test_arbitrary_forwarded_ip_headers_do_not_bypass_rate_limit(client) -> None:
    for index in range(3):
        response = client.post(
            "/api/auth/signup",
            json=_make_signup(f"proxy-{index}@uni.edu", f"PROXY-{index}"),
            headers={"X-Forwarded-For": f"198.51.100.{index + 1}"},
        )
        assert response.status_code == 503
    blocked = client.post(
        "/api/auth/signup",
        json=_make_signup("proxy-last@uni.edu", "PROXY-LAST"),
        headers={"X-Forwarded-For": "203.0.113.99"},
    )
    assert blocked.status_code == 429


def test_rate_limit_configuration_rejects_bad_limits_storage_and_production_memory() -> None:
    with pytest.raises(RuntimeError, match="AUTH_SIGNUP_RATE_LIMIT"):
        validate_rate_limit_configuration({"AUTH_SIGNUP_RATE_LIMIT": "not-a-limit"})
    with pytest.raises(RuntimeError, match="at least one request"):
        validate_rate_limit_configuration({"AUTH_LOGIN_RATE_LIMIT": "0/minute"})
    with pytest.raises(RuntimeError, match="AUTH_RATE_LIMIT_STORAGE_URI") as invalid_storage:
        validate_rate_limit_configuration({"AUTH_RATE_LIMIT_STORAGE_URI": "ftp://user:secret@cache"})
    assert "secret" not in str(invalid_storage.value)
    with pytest.raises(RuntimeError, match="Production requires shared Redis"):
        validate_rate_limit_configuration({"APP_ENV": "production"})
    with pytest.raises(RuntimeError, match="invalid Redis port"):
        validate_rate_limit_configuration({"AUTH_RATE_LIMIT_STORAGE_URI": "redis://cache.example.invalid:99999/0"})

    redis_settings = validate_rate_limit_configuration({
        "APP_ENV": "production",
        "AUTH_RATE_LIMIT_STORAGE_URI": "rediss://cache.example.invalid:6379/0",
    })
    assert redis_settings.storage_uri.startswith("rediss://")


class _InteractiveStdin:
    def isatty(self) -> bool:
        return True


def _provision_args(monkeypatch: pytest.MonkeyPatch, *extra: str) -> None:
    monkeypatch.setattr(sys, "argv", [
        "provision_staff.py", "--email", "admin@uni.edu", "--full-name", "Admin",
        "--role", "ADMIN", *extra,
    ])


def test_provision_cli_prompts_securely_and_never_prints_password(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    supplied = []
    _provision_args(monkeypatch)
    monkeypatch.setattr(sys, "stdin", _InteractiveStdin())
    prompts = iter(["CommandLineSecret-123!", "CommandLineSecret-123!"])
    monkeypatch.setattr(provision_staff, "getpass", lambda prompt: next(prompts))
    monkeypatch.setattr(
        provision_staff,
        "provision_privileged_user",
        lambda **kwargs: supplied.append(kwargs) or SimpleNamespace(role="ADMIN", email="admin@uni.edu", id="test"),
    )

    provision_staff.main()
    output = capsys.readouterr()
    assert supplied[0]["password"] == "CommandLineSecret-123!"
    assert "CommandLineSecret-123!" not in output.out + output.err


def test_provision_cli_fails_closed_without_interactive_terminal(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _provision_args(monkeypatch)
    monkeypatch.setattr(sys, "stdin", type("Pipe", (), {"isatty": lambda self: False})())
    monkeypatch.setattr(provision_staff, "getpass", lambda prompt: pytest.fail("must not read echoed input"))
    monkeypatch.setattr(provision_staff, "provision_privileged_user", lambda **kwargs: pytest.fail("must not provision"))

    with pytest.raises(SystemExit):
        provision_staff.main()
    assert "interactive terminal" in capsys.readouterr().err


def test_provision_cli_fails_closed_when_getpass_warns_about_echo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _provision_args(monkeypatch)
    monkeypatch.setattr(sys, "stdin", _InteractiveStdin())

    def echoed_fallback(prompt: str) -> str:
        warnings.warn("terminal echo cannot be disabled", GetPassWarning)
        return "echoed-password"

    monkeypatch.setattr(provision_staff, "getpass", echoed_fallback)
    monkeypatch.setattr(provision_staff, "provision_privileged_user", lambda **kwargs: pytest.fail("must not provision"))

    with pytest.raises(SystemExit):
        provision_staff.main()
    output = capsys.readouterr()
    assert "secure password entry is unavailable" in output.err
    assert "echoed-password" not in output.out + output.err


def test_provision_cli_unknown_argument_values_are_not_echoed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _provision_args(monkeypatch, "--unexpected", "ArgumentSecret-123!")
    with pytest.raises(SystemExit):
        provision_staff.main()
    output = capsys.readouterr()
    assert "ArgumentSecret-123!" not in output.out + output.err


def test_provision_cli_rejects_password_argument_without_echoing_it(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _provision_args(monkeypatch, "--password", "must-not-be-accepted")
    with pytest.raises(SystemExit):
        provision_staff.main()
    output = capsys.readouterr()
    assert "password arguments are not accepted" in output.err
    assert "must-not-be-accepted" not in output.out + output.err


def test_access_token_lifetime_configuration_fails_closed():
    assert positive_integer_setting(None, "ACCESS_TOKEN_EXPIRE_MINUTES", 60) == 60
    assert positive_integer_setting("45", "ACCESS_TOKEN_EXPIRE_MINUTES", 60) == 45
    with pytest.raises(RuntimeError, match="ACCESS_TOKEN_EXPIRE_MINUTES must be a positive integer"):
        positive_integer_setting("0", "ACCESS_TOKEN_EXPIRE_MINUTES", 60)
    with pytest.raises(RuntimeError, match="ACCESS_TOKEN_EXPIRE_MINUTES must be a positive integer"):
        positive_integer_setting("invalid", "ACCESS_TOKEN_EXPIRE_MINUTES", 60)
