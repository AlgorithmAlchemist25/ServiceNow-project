"""Student login and development-only local provisioning coverage."""

from __future__ import annotations

import pytest

from app.provision_student import (
    StudentProvisioningError,
    provision_local_student,
    validate_development_target,
)
from app.core.security import verify_password
from app.models import Department, StaffProfile, User

TEST_PASSWORD = "test-only-StudentPass123!"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_development_student_can_login_and_access_student_dashboard(client, db_session, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    student = provision_local_student(
        db_session,
        email="local.student@example.test",
        full_name="Local Test Student",
        university_identifier="LOCAL-STUDENT-01",
        password=TEST_PASSWORD,
        app_env="development",
    )

    assert student.role == "STUDENT"
    assert student.is_identity_verified is True  # Test-only mechanism, not real verification.
    assert student.password_hash != TEST_PASSWORD
    assert verify_password(TEST_PASSWORD, student.password_hash)

    login = client.post(
        "/api/auth/login",
        json={"identifier": "LOCAL-STUDENT-01", "password": TEST_PASSWORD},
    )
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "STUDENT"
    token = login.json()["access_token"]

    profile = client.get("/api/auth/me", headers=_auth(token))
    dashboard_tickets = client.get("/api/tickets/my", headers=_auth(token))
    assert profile.status_code == 200
    assert profile.json()["email"] == "local.student@example.test"
    assert dashboard_tickets.status_code == 200
    assert dashboard_tickets.json()["tickets"] == []


def test_student_role_is_isolated_from_staff_and_admin_apis(client, db_session, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    student = provision_local_student(
        db_session,
        email="isolated.student@example.test",
        full_name="Isolated Student",
        university_identifier="LOCAL-STUDENT-02",
        password=TEST_PASSWORD,
        app_env="development",
    )
    department = db_session.query(Department).filter(Department.name == "Academic Office").one()
    staff = User(
        email="role-test.staff@example.test",
        full_name="Role Test Staff",
        role="STAFF",
        password_hash=student.password_hash,
        is_active=True,
    )
    admin = User(
        email="role-test.admin@example.test",
        full_name="Role Test Admin",
        role="ADMIN",
        password_hash=student.password_hash,
        is_active=True,
    )
    db_session.add_all([staff, admin])
    db_session.flush()
    db_session.add(StaffProfile(user_id=staff.id, department_id=department.id, is_available=True))
    db_session.commit()

    tokens = {}
    for user in (student, staff, admin):
        response = client.post(
            "/api/auth/login",
            json={"identifier": user.email, "password": TEST_PASSWORD},
        )
        assert response.status_code == 200
        tokens[user.role] = response.json()["access_token"]

    assert client.get("/api/tickets/my", headers=_auth(tokens["STUDENT"])).status_code == 200
    assert client.get("/api/staff/tickets", headers=_auth(tokens["STUDENT"])).status_code == 403
    assert client.get("/api/admin/users", headers=_auth(tokens["STUDENT"])).status_code == 403
    assert client.get("/api/tickets/my", headers=_auth(tokens["STAFF"])).status_code == 403
    assert client.get("/api/tickets/my", headers=_auth(tokens["ADMIN"])).status_code == 403


def test_development_student_provisioning_rejects_non_development_and_postgres():
    with pytest.raises(StudentProvisioningError, match="APP_ENV=development"):
        validate_development_target("production", "sqlite:///./uniguide_local.db")
    with pytest.raises(StudentProvisioningError, match="APP_ENV=development"):
        validate_development_target("test", "sqlite:///./uniguide_local.db")
    with pytest.raises(StudentProvisioningError, match="SQLite"):
        validate_development_target("development", "postgresql://invalid.invalid/uniguide")
    with pytest.raises(StudentProvisioningError, match="SQLite"):
        validate_development_target("development", "sqlite://")


def test_development_student_provisioning_refuses_missing_database():
    with pytest.raises(StudentProvisioningError, match="must already exist"):
        validate_development_target("development", "sqlite:///./does-not-exist-for-student-test.db")


def test_development_provisioner_never_updates_existing_users(client, db_session, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    existing = User(
        email="existing@example.test",
        full_name="Existing Staff",
        university_identifier="EXISTING-STAFF",
        role="ADMIN",
        password_hash="untouched-hash",
        is_active=True,
        is_identity_verified=False,
    )
    db_session.add(existing)
    db_session.commit()

    with pytest.raises(StudentProvisioningError, match="never updated"):
        provision_local_student(
            db_session,
            email="EXISTING@example.test",
            full_name="Attempted Replacement",
            university_identifier="NEW-STUDENT-01",
            password=TEST_PASSWORD,
            app_env="development",
        )

    db_session.refresh(existing)
    assert existing.role == "ADMIN"
    assert existing.full_name == "Existing Staff"
    assert existing.password_hash == "untouched-hash"
    assert existing.is_identity_verified is False

    with pytest.raises(StudentProvisioningError, match="never updated"):
        provision_local_student(
            db_session,
            email="different@example.test",
            full_name="Attempted Replacement",
            university_identifier="EXISTING-STAFF",
            password=TEST_PASSWORD,
            app_env="development",
        )
    assert db_session.query(User).count() == 1
