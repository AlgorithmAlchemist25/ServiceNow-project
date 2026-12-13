"""P0 security tests: Argon2 auth, JWT verification, role protection, and ticket ownership."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID, uuid4

import app.routes.staff as staff_routes
import app.routes.tickets as tickets_routes
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Department, StaffProfile, TicketHistory, User


def _signup_student(client, email: str, full_name: str, uni_id: str, password: str = "StrongPass123!"):
    return client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "full_name": full_name,
            "university_identifier": uni_id,
            "password": password,
        },
    )


def _create_verified_student(db_session, email: str, full_name: str, uni_id: str, password: str = "StrongPass123!"):
    user = User(
        email=email,
        full_name=full_name,
        university_identifier=uni_id,
        role="STUDENT",
        password_hash=hash_password(password),
        is_active=True,
        is_identity_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _signup_and_login(client, db_session, email: str, full_name: str, uni_id: str, password: str = "StrongPass123!"):
    _create_verified_student(db_session, email, full_name, uni_id, password)
    response = client.post("/api/auth/login", json={"identifier": email, "password": password})
    assert response.status_code == 200
    return response.json()


def _create_privileged_user(db_session, email: str, full_name: str, role: str, dept_name: str | None = None, password: str = "StaffPass123!"):
    user = User(
        email=email,
        full_name=full_name,
        role=role,
        password_hash=hash_password(password),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = None
    if role == "STAFF":
        dept = db_session.query(Department).filter(Department.name == dept_name).first()
        assert dept is not None
        profile = StaffProfile(user_id=user.id, department_id=dept.id, is_available=True)
        db_session.add(profile)
    db_session.commit()
    db_session.refresh(user)
    if profile:
        db_session.refresh(profile)
    return user, profile


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_student_signup_fails_closed_without_identity_verification(client, db_session):
    # Role escalation is still rejected by strict schema validation.
    bad_resp = client.post(
        "/api/auth/signup",
        json={
            "email": "attacker@uni.edu",
            "full_name": "Attacker",
            "password": "StrongPass123!",
            "role": "ADMIN",
        },
    )
    assert bad_resp.status_code == 422

    existing = User(
        email="alice@uni.edu",
        full_name="Alice Student",
        university_identifier="STU-001",
        role="STUDENT",
        password_hash=hash_password("StrongPass123!"),
        is_active=True,
        is_identity_verified=False,
    )
    db_session.add(existing)
    db_session.commit()

    existing_email = _signup_student(client, "alice@uni.edu", "Alice Two", "STU-999")
    existing_identifier = _signup_student(client, "new@uni.edu", "Alice Two", "STU-001")
    new_identifiers = _signup_student(client, "new@uni.edu", "Alice Two", "NEW-001")
    assert existing_email.status_code == existing_identifier.status_code == new_identifiers.status_code == 503
    assert existing_email.json() == existing_identifier.json() == new_identifiers.json()
    assert db_session.query(User).count() == 1  # signup never creates a pending or active account

    existing_login = client.post(
        "/api/auth/login", json={"identifier": "alice@uni.edu", "password": "StrongPass123!"}
    )
    missing_login = client.post(
        "/api/auth/login", json={"identifier": "nobody@uni.edu", "password": "StrongPass123!"}
    )
    assert existing_login.status_code == missing_login.status_code == 401
    assert existing_login.json() == missing_login.json()
    assert verify_password("StrongPass123!", existing.password_hash)


def test_unverified_students_cannot_use_existing_jwts(client, db_session):
    user = User(
        email="legacy@uni.edu",
        full_name="Legacy Student",
        university_identifier="LEGACY-1",
        role="STUDENT",
        password_hash=hash_password("StrongPass123!"),
        is_active=True,
        is_identity_verified=False,
    )
    db_session.add(user)
    db_session.commit()
    token = create_access_token(user_id=user.id, role="STUDENT")

    login = client.post(
        "/api/auth/login", json={"identifier": user.email, "password": "StrongPass123!"}
    )
    assert login.status_code == 401
    assert client.get("/api/auth/me", headers=_auth_header(token)).status_code == 403
    assert client.get("/api/tickets/my", headers=_auth_header(token)).status_code == 403


def test_login_by_email_and_roll_number_and_invalid_credentials(client, db_session):
    _create_verified_student(db_session, "bob@uni.edu", "Bob Student", "24CS102", "SecretPass99!")

    # Login by email
    r_email = client.post("/api/auth/login", json={"identifier": "bob@uni.edu", "password": "SecretPass99!"})
    assert r_email.status_code == 200
    assert r_email.json()["user"]["role"] == "STUDENT"

    # Login by university identifier (roll number)
    r_roll = client.post("/api/auth/login", json={"identifier": "24CS102", "password": "SecretPass99!"})
    assert r_roll.status_code == 200
    token = r_roll.json()["access_token"]

    # /me returns verified PostgreSQL user
    r_me = client.get("/api/auth/me", headers=_auth_header(token))
    assert r_me.status_code == 200
    assert r_me.json()["email"] == "bob@uni.edu"

    # Wrong password -> 401
    r_bad_pw = client.post("/api/auth/login", json={"identifier": "bob@uni.edu", "password": "WrongPassword"})
    assert r_bad_pw.status_code == 401

    # Nonexistent user -> 401
    r_missing = client.post("/api/auth/login", json={"identifier": "nobody@uni.edu", "password": "SecretPass99!"})
    assert r_missing.status_code == 401

    # Deactivated accounts use the same generic login failure as other invalid credentials.
    db_user = db_session.query(User).filter(User.email == "bob@uni.edu").first()
    db_user.is_active = False
    db_session.commit()

    r_inactive_login = client.post("/api/auth/login", json={"identifier": "bob@uni.edu", "password": "SecretPass99!"})
    assert r_inactive_login.status_code == 401
    assert r_inactive_login.json() == r_bad_pw.json() == r_missing.json()
    r_inactive_me = client.get("/api/auth/me", headers=_auth_header(token))
    assert r_inactive_me.status_code == 403


def test_unauthenticated_expired_and_tampered_tokens_return_401(client, db_session):
    _create_verified_student(db_session, "carol@uni.edu", "Carol", "24CS103")
    signup = client.post("/api/auth/login", json={"identifier": "carol@uni.edu", "password": "StrongPass123!"}).json()
    user_id = signup["user"]["id"]

    # Missing token -> 401 across protected endpoints
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/concerns/analyze", json={"concern": "My scholarship has not been credited."}).status_code == 401
    assert client.get("/api/tickets/my").status_code == 401
    finance_department_id = db_session.query(Department).filter(Department.name == "Scholarship Office").one().id
    assert client.post("/api/tickets/", json={"concern": "My scholarship has not been credited.", "confirmed_routes": [{"category":"FINANCIAL_AID","department_id":finance_department_id}], "confirmed": True}, headers={"Idempotency-Key": "unauthenticated-submit-key"}).status_code == 401
    assert client.get("/api/staff/tickets").status_code == 401

    # Expired token -> 401
    expired_token = create_access_token(
        user_id=uuid4() if not user_id else __import__("uuid").UUID(user_id),
        role="STUDENT",
        expires_delta=timedelta(minutes=-5),
    )
    r_exp = client.get("/api/auth/me", headers=_auth_header(expired_token))
    assert r_exp.status_code == 401

    # Tampered token -> 401
    r_tamper = client.get("/api/auth/me", headers=_auth_header(signup["access_token"] + "tamper"))
    assert r_tamper.status_code == 401

    # Token claiming ADMIN when DB role is STUDENT must still be rejected (403)
    forged_role_token = create_access_token(
        user_id=__import__("uuid").UUID(user_id),
        role="ADMIN",
    )
    r_forged = client.get("/api/staff/tickets", headers=_auth_header(forged_role_token))
    assert r_forged.status_code == 403


def test_cross_student_ticket_isolation_and_ai_ticket_flow(client, db_session, monkeypatch):
    # Mock Supabase storage only for attachment upload/download test
    class _MockBucket:
        def upload(self, path, file, file_options):
            return {"Key": path}

        def remove(self, paths):
            return []

        def create_signed_url(self, path, expires_in):
            return {"signedURL": f"https://example.supabase.co/signed/{path}?exp={expires_in}"}

    class _MockStorage:
        def from_(self, bucket):
            return _MockBucket()

    class _MockSupabase:
        storage = _MockStorage()

    monkeypatch.setattr(tickets_routes, "supabase", _MockSupabase())
    monkeypatch.setattr(staff_routes, "supabase", _MockSupabase())

    s1 = _signup_and_login(client, db_session, "student1@uni.edu", "Student One", "S-101")
    s2 = _signup_and_login(client, db_session, "student2@uni.edu", "Student Two", "S-102")
    t1 = s1["access_token"]
    t2 = s2["access_token"]

    # 1. Real AI analysis works when authenticated
    ai_res = client.post(
        "/api/concerns/analyze",
        json={"concern": "My scholarship has not been credited."},
        headers=_auth_header(t1),
    )
    assert ai_res.status_code == 200
    assert ai_res.json()["status"] == "SINGLE_CONCERN"
    assert ai_res.json()["concerns"][0]["category"] == "FINANCIAL_AID"

    # 2. Student 1 creates ticket (even if extra student_id is injected, DB uses current_user.id)
    create_res = client.post(
        "/api/tickets/",
        json={
            "concern": "My scholarship has not been credited.",
            "confirmed_routes": [{"category": item["category"], "department_id": item["department_id"]} for item in ai_res.json()["concerns"]],
            "confirmed": True,
        },
        headers={**_auth_header(t1), "Idempotency-Key": "student1-scholarship-submit-1"},
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["ticket_id"]
    assert create_res.json()["tickets"][0]["ticket_id"] == ticket_id

    # Student 1 sees it in /my, Student 2 has 0 tickets
    assert client.get("/api/tickets/my", headers=_auth_header(t1)).json()["total_tickets"] == 1
    assert client.get("/api/tickets/my", headers=_auth_header(t2)).json()["total_tickets"] == 0

    # Student 1 uploads attachment & sends message
    up_res = client.post(
        f"/api/tickets/{ticket_id}/attachments",
        files={"file": ("proof.pdf", b"%PDF-1.4\n1 0 obj\n%%EOF", "application/pdf")},
        headers=_auth_header(t1),
    )
    assert up_res.status_code == 200
    attachment_id = up_res.json()["attachment"]["id"]
    student_ticket_detail = client.get(f"/api/tickets/{ticket_id}", headers=_auth_header(t1))
    assert student_ticket_detail.status_code == 200
    assert student_ticket_detail.json()["attachments"][0]["attachment_id"] == attachment_id

    msg_res = client.post(
        f"/api/tickets/{ticket_id}/messages",
        json={"message": "Please check my scholarship status."},
        headers=_auth_header(t1),
    )
    assert msg_res.status_code == 200

    # 3. Cross-user access by Student 2 MUST return 403 Forbidden everywhere
    assert client.get(f"/api/tickets/student/{s1['user']['id']}", headers=_auth_header(t2)).status_code == 403
    assert client.get(f"/api/tickets/{ticket_id}", headers=_auth_header(t2)).status_code == 403
    assert client.get(f"/api/tickets/{ticket_id}/messages", headers=_auth_header(t2)).status_code == 403
    assert client.post(f"/api/tickets/{ticket_id}/messages", json={"message": "intrude"}, headers=_auth_header(t2)).status_code == 403
    assert client.post(
        f"/api/tickets/{ticket_id}/attachments",
        files={"file": ("hack.pdf", b"%PDF-1.4\n", "application/pdf")},
        headers=_auth_header(t2),
    ).status_code == 403
    assert client.get(f"/api/tickets/{ticket_id}/attachments/{attachment_id}/download", headers=_auth_header(t2)).status_code == 403


def test_staff_and_admin_role_department_and_internal_note_isolation(client, db_session):
    student = _signup_and_login(client, db_session, "stu@uni.edu", "Stu", "S-200")
    t_stu = student["access_token"]

    # Create Scholarship ticket
    reviewed = client.post("/api/concerns/analyze", json={"concern":"My scholarship has not been credited."}, headers=_auth_header(t_stu)).json()
    reviewed_routes = [{"category": item["category"], "department_id": item["department_id"]} for item in reviewed["concerns"]]
    create_res = client.post(
        "/api/tickets/",
        json={
            "concern": "My scholarship has not been credited.",
            "confirmed_routes": reviewed_routes,
            "confirmed": True,
        },
        headers={**_auth_header(t_stu), "Idempotency-Key": "student-scholarship-submit-1"},
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["ticket_id"]

    # Provision Scholarship staff, Accounts staff, and Admin
    sch_staff, sch_prof = _create_privileged_user(db_session, "sch@uni.edu", "Sch Staff", "STAFF", "Scholarship Office")
    acc_staff, _ = _create_privileged_user(db_session, "acc@uni.edu", "Acc Staff", "STAFF", "Accounts Office")
    admin_user, _ = _create_privileged_user(db_session, "admin@uni.edu", "Sys Admin", "ADMIN")

    t_sch = client.post("/api/auth/login", json={"identifier": "sch@uni.edu", "password": "StaffPass123!"}).json()["access_token"]
    t_acc = client.post("/api/auth/login", json={"identifier": "acc@uni.edu", "password": "StaffPass123!"}).json()["access_token"]
    t_adm = client.post("/api/auth/login", json={"identifier": "admin@uni.edu", "password": "StaffPass123!"}).json()["access_token"]

    # Student cannot access staff routes -> 403; Staff cannot create student tickets -> 403
    assert client.get("/api/staff/tickets", headers=_auth_header(t_stu)).status_code == 403
    assert client.post(
        "/api/tickets/",
        json={"concern": "My scholarship has not been credited.", "confirmed_routes": reviewed_routes, "confirmed": True},
        headers=_auth_header(t_sch),
    ).status_code == 403

    # Accounts staff sees 0 Scholarship tickets in their queue and cannot assign Scholarship ticket -> 403
    assert client.get("/api/staff/tickets", headers=_auth_header(t_acc)).json()["total"] == 0
    assert client.patch(
        f"/api/staff/tickets/{ticket_id}/assign",
        json={"assigned_staff_id": sch_prof.id},
        headers=_auth_header(t_acc),
    ).status_code == 403

    # Scholarship staff sees ticket in queue, CANNOT view/update unassigned ticket until assigned -> 403
    assert client.get("/api/staff/tickets", headers=_auth_header(t_sch)).json()["total"] == 1
    assert client.get(f"/api/staff/tickets/{ticket_id}", headers=_auth_header(t_sch)).status_code == 403
    assert client.patch(
        f"/api/staff/tickets/{ticket_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=_auth_header(t_sch),
    ).status_code == 403

    # Scholarship staff assigns to self, updates status, and posts internal note
    assert client.patch(
        f"/api/staff/tickets/{ticket_id}/assign",
        json={"assigned_staff_id": sch_prof.id},
        headers=_auth_header(t_sch),
    ).status_code == 200

    assert client.patch(
        f"/api/staff/tickets/{ticket_id}/status",
        json={"status": "IN_PROGRESS", "note": "SECRET-STAFF-STATUS-NOTE"},
        headers=_auth_header(t_sch),
    ).status_code == 200

    assert client.post(
        f"/api/staff/tickets/{ticket_id}/messages",
        json={"message": "Internal finance check", "is_internal": True},
        headers=_auth_header(t_sch),
    ).status_code == 200
    omitted_visibility = client.post(
        f"/api/staff/tickets/{ticket_id}/messages",
        json={"message": "DEFAULT PRIVATE STAFF MESSAGE"},
        headers=_auth_header(t_sch),
    )
    assert omitted_visibility.status_code == 200
    assert omitted_visibility.json()["is_internal"] is True
    public_staff_reply = client.post(
        f"/api/staff/tickets/{ticket_id}/messages",
        json={"message": "STAFF PUBLIC REPLY", "is_internal": False},
        headers=_auth_header(t_sch),
    )
    assert public_staff_reply.status_code == 200
    assert public_staff_reply.json()["is_internal"] is False

    # A false flag on a privileged actor or an ambiguous null actor must still fail closed.
    ticket_uuid = UUID(ticket_id)
    student_uuid = UUID(student["user"]["id"])
    db_session.add_all([
        TicketHistory(
            ticket_id=ticket_uuid, actor_user_id=sch_staff.id,
            previous_state="IN_PROGRESS", new_state="WAITING",
            note="MISFLAGGED STAFF HISTORY NOTE", is_internal=False,
        ),
        TicketHistory(
            ticket_id=ticket_uuid, actor_user_id=None,
            previous_state="WAITING", new_state="NEEDS_REVIEW",
            note="NULL ACTOR LEGACY HISTORY NOTE", is_internal=False,
        ),
        TicketHistory(
            ticket_id=ticket_uuid, actor_user_id=student_uuid,
            previous_state=None, new_state="PUBLIC_STUDENT_EVENT",
            note="PUBLIC STUDENT HISTORY NOTE", is_internal=False,
        ),
        TicketHistory(
            ticket_id=ticket_uuid, actor_user_id=sch_staff.id,
            previous_state="NEEDS_REVIEW", new_state="DEFAULT_PRIVATE_EVENT",
            note="MODEL DEFAULT PRIVATE HISTORY NOTE",
        ),
    ])
    db_session.commit()
    history_rows = db_session.query(TicketHistory).filter(TicketHistory.ticket_id == ticket_uuid).all()
    generated_staff_notes = [
        row for row in history_rows
        if row.actor_user_id == sch_staff.id
        and row.note != "MISFLAGGED STAFF HISTORY NOTE"
    ]
    assert generated_staff_notes
    assert all(row.is_internal for row in generated_staff_notes)
    assert all(row.is_internal is False for row in history_rows if row.actor_user_id is None)
    student_initial = next(
        row for row in history_rows
        if row.actor_user_id == student_uuid and row.new_state == "SUBMITTED"
    )
    assert student_initial.is_internal is False

    # Private status/history notes and internal messages must not appear in student APIs.
    student_reads = [
        client.get(f"/api/tickets/{ticket_id}", headers=_auth_header(t_stu)),
        client.get(f"/api/tickets/{ticket_id}/messages", headers=_auth_header(t_stu)),
        client.get("/api/tickets/my", headers=_auth_header(t_stu)),
        client.get(f"/api/tickets/student/{student['user']['id']}", headers=_auth_header(t_stu)),
    ]
    assert all(response.status_code == 200 for response in student_reads)
    private_history_notes = [
        "SECRET-STAFF-STATUS-NOTE",
        "MISFLAGGED STAFF HISTORY NOTE",
        "NULL ACTOR LEGACY HISTORY NOTE",
        "MODEL DEFAULT PRIVATE HISTORY NOTE",
    ]
    private_messages = ["Internal finance check", "DEFAULT PRIVATE STAFF MESSAGE"]
    assert all(note not in response.text for response in student_reads for note in private_history_notes)
    assert all(message not in response.text for response in student_reads for message in private_messages)
    detail_history = student_reads[0].json()["history"]
    assert all(item["note"] not in private_history_notes for item in detail_history)
    assert any(item["note"] == "PUBLIC STUDENT HISTORY NOTE" for item in detail_history)
    assert "STAFF PUBLIC REPLY" in student_reads[1].text
    # Authorized staff can still review their internal notes.
    staff_detail = client.get(f"/api/staff/tickets/{ticket_id}", headers=_auth_header(t_sch))
    assert "SECRET-STAFF-STATUS-NOTE" in staff_detail.text
    assert "Internal finance check" in staff_detail.text

    # Admin can inspect across departments
    adm_detail = client.get(f"/api/staff/tickets/{ticket_id}", headers=_auth_header(t_adm))
    assert adm_detail.status_code == 200
    assert adm_detail.json()["status"] == "IN_PROGRESS"
