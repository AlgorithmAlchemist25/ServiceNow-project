from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID

from sqlalchemy import create_engine, update
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.database import Base
from app.models import ConcernCategory, Department, StaffProfile, Ticket, TicketSubmission, User


def _user(db, email: str, role: str, password: str = "StrongPass123!", verified: bool = True) -> User:
    row = User(
        email=email,
        full_name=email.split("@")[0].replace(".", " ").title(),
        university_identifier=f"ID-{email.split('@')[0]}",
        role=role,
        password_hash=hash_password(password),
        is_active=True,
        is_identity_verified=verified if role == "STUDENT" else False,
    )
    db.add(row)
    db.flush()
    return row


def _login(client, user: User, password: str = "StrongPass123!") -> str:
    response = client.post("/api/auth/login", json={"identifier": user.email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _confirmed_routes(client, token: str, concern: str, clarification_answer: str | None = None) -> list[dict[str, int | str]]:
    response = client.post(
        "/api/concerns/analyze",
        json={"concern": concern, "clarification_answer": clarification_answer},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    return [
        {"category": item["category"], "department_id": item["department_id"]}
        for item in response.json()["concerns"]
    ]


def _create_confirmed_ticket(client, token: str, key: str = "confirmed-request-key-0001") -> dict:
    concern = "My scholarship has not been credited."
    routes = _confirmed_routes(client, token, concern)
    response = client.post(
        "/api/tickets/",
        json={"concern": concern, "confirmed_routes": routes, "confirmed": True},
        headers={**_auth(token), "Idempotency-Key": key},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_ai_clarification_multi_concern_and_ticket_confirmation_are_integrated(client, db_session):
    student = _user(db_session, "workflow.student@uni.edu", "STUDENT")
    db_session.commit()
    token = _login(client, student)

    before = client.get("/api/tickets/my", headers=_auth(token)).json()["total_tickets"]
    ambiguous = client.post(
        "/api/concerns/analyze",
        json={"concern": "I have a problem with my college."},
        headers=_auth(token),
    )
    assert ambiguous.status_code == 200
    assert ambiguous.json()["status"] == "NEEDS_CLARIFICATION"
    assert client.get("/api/tickets/my", headers=_auth(token)).json()["total_tickets"] == before

    clarified = client.post(
        "/api/concerns/analyze",
        json={"concern": "I have a problem with my college.", "clarification_answer": "My scholarship has not been credited."},
        headers=_auth(token),
    )
    assert clarified.status_code == 200
    assert clarified.json()["status"] == "SINGLE_CONCERN"
    assert clarified.json()["concerns"][0]["category"] == "FINANCIAL_AID"

    multi = client.post(
        "/api/concerns/analyze",
        json={"concern": "My scholarship is delayed and my attendance is low."},
        headers=_auth(token),
    )
    assert multi.status_code == 200
    assert multi.json()["status"] == "MULTI_CONCERN"
    codes = [item["category"] for item in multi.json()["concerns"]]
    routes = [{"category": item["category"], "department_id": item["department_id"]} for item in multi.json()["concerns"]]
    assert codes == ["FINANCIAL_AID", "ACADEMIC_ADVISING"]
    created = client.post(
        "/api/tickets/",
        json={
            "concern": "My scholarship is delayed and my attendance is low.",
            "confirmed_routes": routes,
            "confirmed": True,
        },
        headers={**_auth(token), "Idempotency-Key": "multi-request-confirmation-001"},
    )
    assert created.status_code == 201, created.text
    ticket_ids = [item["ticket_id"] for item in created.json()["tickets"]]
    assert len(ticket_ids) == 2
    assert created.json()["tickets"][0]["parent_ticket_id"] is None
    assert created.json()["tickets"][1]["parent_ticket_id"] == ticket_ids[0]
    assert len({item["ticket_number"] for item in created.json()["tickets"]}) == 2
    assert db_session.query(TicketSubmission).filter(TicketSubmission.student_id == student.id).count() == 1


def test_confirmation_idempotency_replay_and_conflict(client, db_session):
    student = _user(db_session, "idempotent.student@uni.edu", "STUDENT")
    db_session.commit()
    token = _login(client, student)
    key = "one-confirmation-key-0000001"
    concern = "My scholarship has not been credited."
    routes = _confirmed_routes(client, token, concern)
    first = client.post(
        "/api/tickets/",
        json={"concern": concern, "confirmed_routes": routes, "confirmed": True},
        headers={**_auth(token), "Idempotency-Key": key},
    )
    replay = client.post(
        "/api/tickets/",
        json={"concern": concern, "confirmed_routes": routes, "confirmed": True},
        headers={**_auth(token), "Idempotency-Key": key},
    )
    conflict = client.post(
        "/api/tickets/",
        json={"concern": "My semester receipt is not updated.", "confirmed_routes": routes, "confirmed": True},
        headers={**_auth(token), "Idempotency-Key": key},
    )
    assert first.status_code == 201
    assert replay.status_code == 200
    assert replay.json()["submission_id"] == first.json()["submission_id"]
    assert replay.json()["ticket_id"] == first.json()["ticket_id"]
    assert conflict.status_code == 409
    assert db_session.query(Ticket).filter(Ticket.student_id == student.id).count() == 1
    assert db_session.query(TicketSubmission).filter(TicketSubmission.student_id == student.id).count() == 1


def test_route_change_after_student_review_requires_reconfirmation(client, db_session):
    student = _user(db_session, "stale-route.student@uni.edu", "STUDENT")
    admin = _user(db_session, "stale-route.admin@uni.edu", "ADMIN")
    db_session.commit()
    student_token = _login(client, student)
    admin_token = _login(client, admin)
    concern = "My scholarship has not been credited."
    reviewed_routes = _confirmed_routes(client, student_token, concern)

    department_response = client.post(
        "/api/admin/departments",
        json={"name": "Temporary Scholarship Review Team"},
        headers=_auth(admin_token),
    )
    assert department_response.status_code == 201
    category = db_session.query(ConcernCategory).filter(ConcernCategory.code == "FINANCIAL_AID").one()
    changed_rule = client.post(
        "/api/admin/routing-rules",
        json={"category_id": category.id, "department_id": department_response.json()["id"], "priority_policy": "NORMAL", "is_active": True},
        headers=_auth(admin_token),
    )
    assert changed_rule.status_code == 201

    response = client.post(
        "/api/tickets/",
        json={"concern": concern, "confirmed_routes": reviewed_routes, "confirmed": True},
        headers={**_auth(student_token), "Idempotency-Key": "stale-route-confirmation-0001"},
    )
    assert response.status_code == 409
    assert "routes have changed" in response.json()["detail"]
    assert db_session.query(Ticket).filter(Ticket.student_id == student.id).count() == 0


def test_configured_low_priority_is_applied_to_confirmed_ticket(client, db_session):
    student = _user(db_session, "low-priority.student@uni.edu", "STUDENT")
    admin = _user(db_session, "low-priority.admin@uni.edu", "ADMIN")
    db_session.commit()
    student_token = _login(client, student)
    admin_token = _login(client, admin)
    category = db_session.query(ConcernCategory).filter(ConcernCategory.code == "FINANCIAL_AID").one()
    department = db_session.query(Department).filter(Department.name == "Scholarship Office").one()

    configured = client.post(
        "/api/admin/routing-rules",
        json={
            "category_id": category.id,
            "department_id": department.id,
            "priority_policy": "LOW",
            "is_active": True,
        },
        headers=_auth(admin_token),
    )
    assert configured.status_code == 201, configured.text

    created = _create_confirmed_ticket(client, student_token, "configured-low-priority-key-01")
    assert created["tickets"][0]["priority"] == "LOW"


def test_staff_loses_access_to_prior_department_tickets_after_transfer(client, db_session):
    student = _user(db_session, "transfer.student@uni.edu", "STUDENT")
    staff_user = _user(db_session, "transfer.staff@uni.edu", "STAFF")
    admin = _user(db_session, "transfer.admin@uni.edu", "ADMIN")
    db_session.flush()
    original_department = db_session.query(Department).filter(Department.name == "Scholarship Office").one()
    profile = StaffProfile(user_id=staff_user.id, department_id=original_department.id, is_available=True)
    db_session.add(profile)
    db_session.commit()

    student_token, staff_token, admin_token = (_login(client, user) for user in (student, staff_user, admin))
    created = _create_confirmed_ticket(client, student_token, "transfer-department-ticket-key-01")
    ticket_id = created["ticket_id"]
    assert client.post(f"/api/staff/tickets/{ticket_id}/claim", headers=_auth(staff_token)).status_code == 200

    new_department = client.post(
        "/api/admin/departments",
        json={"name": "Transfer Destination Team"},
        headers=_auth(admin_token),
    )
    assert new_department.status_code == 201, new_department.text
    moved = client.patch(
        f"/api/admin/staff/{profile.id}?department_id={new_department.json()['id']}",
        headers=_auth(admin_token),
    )
    assert moved.status_code == 200, moved.text

    assert client.get(f"/api/staff/tickets/{ticket_id}", headers=_auth(staff_token)).status_code == 403
    assert client.get(f"/api/staff/tickets/{ticket_id}/messages", headers=_auth(staff_token)).status_code == 403
    assert client.post(
        f"/api/staff/tickets/{ticket_id}/messages",
        json={"message": "Should be denied"},
        headers=_auth(staff_token),
    ).status_code == 403
    assert client.patch(
        f"/api/staff/tickets/{ticket_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=_auth(staff_token),
    ).status_code == 403
    assert client.get(
        f"/api/staff/tickets/{ticket_id}/attachments/999/download",
        headers=_auth(staff_token),
    ).status_code == 403

def test_staff_claim_lifecycle_public_private_messages_feedback_and_history(client, db_session):
    student = _user(db_session, "lifecycle.student@uni.edu", "STUDENT")
    first_staff = _user(db_session, "lifecycle.staff1@uni.edu", "STAFF")
    second_staff = _user(db_session, "lifecycle.staff2@uni.edu", "STAFF")
    db_session.flush()
    department = db_session.query(Department).filter(Department.name == "Scholarship Office").one()
    first_profile = StaffProfile(user_id=first_staff.id, department_id=department.id, is_available=True)
    second_profile = StaffProfile(user_id=second_staff.id, department_id=department.id, is_available=True)
    db_session.add_all([first_profile, second_profile])
    db_session.commit()
    student_token, first_token, second_token = (_login(client, row) for row in (student, first_staff, second_staff))
    created = _create_confirmed_ticket(client, student_token, "staff-lifecycle-key-000001")
    ticket_id = created["ticket_id"]

    claim = client.post(f"/api/staff/tickets/{ticket_id}/claim", headers=_auth(first_token))
    competing_claim = client.post(f"/api/staff/tickets/{ticket_id}/claim", headers=_auth(second_token))
    assert claim.status_code == 200
    assert claim.json()["assigned_staff_id"] == first_profile.id
    assert competing_claim.status_code == 409

    assert client.patch(f"/api/staff/tickets/{ticket_id}/status", json={"status":"IN_PROGRESS","note":"Private status note"}, headers=_auth(first_token)).status_code == 200
    assert client.post(f"/api/staff/tickets/{ticket_id}/messages", json={"message":"Private investigation detail","is_internal":True}, headers=_auth(first_token)).json()["is_internal"] is True
    assert client.post(f"/api/staff/tickets/{ticket_id}/messages", json={"message":"We are reviewing your request.","is_internal":False}, headers=_auth(first_token)).json()["is_internal"] is False

    student_detail = client.get(f"/api/tickets/{ticket_id}", headers=_auth(student_token))
    student_messages = client.get(f"/api/tickets/{ticket_id}/messages", headers=_auth(student_token))
    assert student_detail.status_code == 200
    assert student_messages.status_code == 200
    assert "Private status note" not in student_detail.text
    assert "Private investigation detail" not in student_detail.text + student_messages.text
    assert "We are reviewing your request." in student_messages.text
    assert {row["new_state"] for row in student_detail.json()["history"]} >= {"SUBMITTED", "IN_PROGRESS"}
    assert all(row["note"] is None for row in student_detail.json()["history"] if row["new_state"] in {"IN_PROGRESS", "RESOLVED"})
    assert all("note" not in row or row["note"] is None for row in student_detail.json()["history"] if row["new_state"] != "SUBMITTED")

    bad_resolution = client.patch(f"/api/staff/tickets/{ticket_id}/status", json={"status":"RESOLVED"}, headers=_auth(first_token))
    assert bad_resolution.status_code == 422
    resolved = client.patch(f"/api/staff/tickets/{ticket_id}/status", json={"status":"RESOLVED","note":"Resolution: scholarship record was corrected."}, headers=_auth(first_token))
    assert resolved.status_code == 200
    resolved_history = client.get(f"/api/tickets/{ticket_id}", headers=_auth(student_token)).json()["history"]
    assert any(row["new_state"] == "RESOLVED" and row["note"] is None for row in resolved_history)
    assert client.post(f"/api/tickets/{ticket_id}/feedback", json={"rating":5,"feedback_text":"Helpful response"}, headers=_auth(student_token)).status_code == 201
    assert client.post(f"/api/tickets/{ticket_id}/feedback", json={"rating":4}, headers=_auth(student_token)).status_code == 409


def test_admin_api_role_boundary_crud_ticket_assignment_and_analytics(client, db_session):
    student = _user(db_session, "adminflow.student@uni.edu", "STUDENT")
    admin = _user(db_session, "adminflow.admin@uni.edu", "ADMIN")
    staff_user = _user(db_session, "adminflow.staff@uni.edu", "STAFF")
    db_session.flush()
    department = db_session.query(Department).filter(Department.name == "Scholarship Office").one()
    staff_profile = StaffProfile(user_id=staff_user.id, department_id=department.id, is_available=True)
    db_session.add(staff_profile)
    db_session.commit()
    student_token, admin_token, staff_token = (_login(client, row) for row in (student, admin, staff_user))
    ticket = _create_confirmed_ticket(client, student_token, "adminflow-ticket-confirmation-01")

    assert client.get("/api/admin/users", headers=_auth(student_token)).status_code == 403
    assert client.get("/api/admin/analytics", headers=_auth(staff_token)).status_code == 403
    assert client.get("/api/admin/users", headers=_auth(admin_token)).status_code == 200
    assert client.patch(f"/api/admin/users/{admin.id}", json={"is_active":False}, headers=_auth(admin_token)).status_code == 400
    assert client.get("/api/admin/staff", headers=_auth(admin_token)).json()["total"] == 1

    created_category = client.post("/api/admin/categories", json={"code":"PORTAL_TEST_CATEGORY","label":"Portal Test Category","description":"Test management configuration"}, headers=_auth(admin_token))
    assert created_category.status_code == 201
    edited_category = client.patch(f"/api/admin/categories/{created_category.json()['id']}", json={"label":"Updated Portal Category"}, headers=_auth(admin_token))
    assert edited_category.status_code == 200
    assert edited_category.json()["label"] == "Updated Portal Category"

    staff_edit = client.patch(f"/api/admin/staff/{staff_profile.id}?department_id={department.id}&is_available=false", headers=_auth(admin_token))
    assert staff_edit.status_code == 200
    assert staff_edit.json()["is_available"] is False
    client.patch(f"/api/admin/staff/{staff_profile.id}?department_id={department.id}&is_available=true", headers=_auth(admin_token))
    created_dept = client.post("/api/admin/departments", json={"name":"Portal Test Department","contact_details":"support@example.edu","office_hours":"Weekdays"}, headers=_auth(admin_token))
    assert created_dept.status_code == 201
    edited_dept = client.patch(f"/api/admin/departments/{created_dept.json()['id']}", json={"office_hours":"Weekdays 9–5"}, headers=_auth(admin_token))
    assert edited_dept.status_code == 200
    assert edited_dept.json()["office_hours"] == "Weekdays 9–5"

    category = db_session.query(ConcernCategory).filter(ConcernCategory.code == "FINANCIAL_AID").one()
    rule = client.post("/api/admin/routing-rules", json={"category_id":category.id,"department_id":department.id,"priority_policy":"HIGH","is_active":True}, headers=_auth(admin_token))
    assert rule.status_code == 201
    assert client.get("/api/admin/routing-rules", headers=_auth(admin_token)).status_code == 200

    update = client.patch(f"/api/admin/tickets/{ticket['ticket_id']}", json={"priority":"URGENT","assigned_staff_id":staff_profile.id}, headers=_auth(admin_token))
    assert update.status_code == 200, update.text
    assert update.json()["priority"] == "URGENT"
    assert update.json()["assigned_staff_id"] == staff_profile.id
    invalid_transition = client.patch(f"/api/admin/tickets/{ticket['ticket_id']}", json={"status":"RESOLVED"}, headers=_auth(admin_token))
    assert invalid_transition.status_code == 409
    status_change = client.patch(f"/api/admin/tickets/{ticket['ticket_id']}", json={"status":"IN_PROGRESS"}, headers=_auth(admin_token))
    assert status_change.status_code == 200
    analytics = client.get("/api/admin/analytics?days=28", headers=_auth(admin_token))
    assert analytics.status_code == 200
    assert analytics.json()["total_tickets"] == 1
    assert analytics.json()["category_counts"]
    assert client.get("/api/admin/tickets", headers=_auth(student_token)).status_code == 403



def test_logout_revokes_the_active_access_token(client, db_session):
    student = _user(db_session, "logout.student@uni.edu", "STUDENT")
    db_session.commit()
    token = _login(client, student)
    assert client.get("/api/auth/me", headers=_auth(token)).status_code == 200
    logout = client.post("/api/auth/logout", headers=_auth(token))
    assert logout.status_code == 204
    assert client.get("/api/auth/me", headers=_auth(token)).status_code == 401


def test_concurrent_conditional_claim_assigns_ticket_once(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'concurrent-claims.sqlite'}",
        connect_args={"timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    sessions = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    with sessions() as db:
        department = Department(name="Concurrent Claim Department", is_active=True)
        category = ConcernCategory(code="CONCURRENT_TEST", label="Concurrent test", is_active=True)
        student = User(
            email="concurrent.student@uni.edu", full_name="Concurrent Student",
            university_identifier="CONCURRENT-STUDENT", role="STUDENT",
            password_hash="unused-test-hash", is_active=True, is_identity_verified=True,
        )
        staff_users = [
            User(
                email=f"concurrent.staff{index}@uni.edu", full_name=f"Concurrent Staff {index}",
                university_identifier=f"CONCURRENT-STAFF-{index}", role="STAFF",
                password_hash="unused-test-hash", is_active=True,
            )
            for index in (1, 2)
        ]
        db.add_all([department, category, student, *staff_users])
        db.flush()
        profiles = [
            StaffProfile(user_id=user.id, department_id=department.id, is_available=True)
            for user in staff_users
        ]
        db.add_all(profiles)
        db.flush()
        ticket = Ticket(
            ticket_number="UG-CONCURRENT-0001", student_id=student.id,
            category_id=category.id, department_id=department.id,
            description="Concurrent claim test", priority="NORMAL", status="SUBMITTED",
        )
        db.add(ticket)
        db.commit()
        ticket_id = ticket.id
        department_id = department.id
        profile_ids = [profile.id for profile in profiles]

    start_together = Barrier(2)

    def attempt_claim(profile_id: int) -> int:
        start_together.wait(timeout=10)
        with sessions() as db:
            result = db.execute(
                update(Ticket)
                .where(
                    Ticket.id == ticket_id,
                    Ticket.department_id == department_id,
                    Ticket.assigned_staff_id.is_(None),
                )
                .values(assigned_staff_id=profile_id)
            )
            db.commit()
            return result.rowcount

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(attempt_claim, profile_ids))
        assert sorted(outcomes) == [0, 1]
        with sessions() as db:
            stored = db.query(Ticket.assigned_staff_id).filter(Ticket.id == ticket_id).scalar()
            assert stored in profile_ids
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
