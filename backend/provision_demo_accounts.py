
from getpass import getpass

from app.database import SessionLocal
from app.core.security import hash_password
from app.models import User, Department, StaffProfile


STUDENT_EMAIL = "test.student@uniguide.local"
STAFF_EMAIL = "test.staff@uniguide.local"
ADMIN_EMAIL = "demo.admin@uniguide.local"

db = SessionLocal()

try:
    student = db.query(User).filter(User.email == STUDENT_EMAIL).first()
    staff = db.query(User).filter(User.email == STAFF_EMAIL).first()

    if not student or student.role != "STUDENT":
        raise RuntimeError("Expected existing STUDENT demo account was not found.")

    if not staff or staff.role != "STAFF":
        raise RuntimeError("Expected existing STAFF demo account was not found.")

    if db.query(User).filter(User.email == ADMIN_EMAIL).first():
        raise RuntimeError("Admin demo email already exists. Stopping to avoid overwriting.")

    department = db.query(Department).filter(
        Department.name == "Scholarship Office"
    ).first()

    if not department:
        raise RuntimeError("Scholarship Office department was not found.")

    print("Set passwords for the three demo accounts.")
    print("Passwords must be at least 8 characters.")
    print("Input is hidden while typing.\n")

    student_password = getpass("Student password: ")
    staff_password = getpass("Staff password: ")
    admin_password = getpass("Admin password: ")

    student.password_hash = hash_password(student_password)
    student.is_active = True
    student.is_identity_verified = True

    staff.password_hash = hash_password(staff_password)
    staff.is_active = True

    profile = db.query(StaffProfile).filter(
        StaffProfile.user_id == staff.id
    ).first()

    if profile is None:
        db.add(StaffProfile(
            user_id=staff.id,
            department_id=department.id,
            is_available=True
        ))
    else:
        profile.department_id = department.id

    admin = User(
        email=ADMIN_EMAIL,
        full_name="UniGuide Demo Administrator",
        university_identifier="ADMIN-DEMO-001",
        role="ADMIN",
        password_hash=hash_password(admin_password),
        is_active=True,
        is_identity_verified=False
    )

    if db.query(User).filter(
        User.university_identifier == "ADMIN-DEMO-001"
    ).first():
        raise RuntimeError("Admin university ID already exists. Stopping.")

    db.add(admin)
    db.commit()

    print("\nSUCCESS: Demo accounts provisioned.")
    print("Student:", STUDENT_EMAIL)
    print("Staff:", STAFF_EMAIL)
    print("Admin:", ADMIN_EMAIL)
    print("Staff department: Scholarship Office")

except Exception:
    db.rollback()
    raise

finally:
    db.close()
