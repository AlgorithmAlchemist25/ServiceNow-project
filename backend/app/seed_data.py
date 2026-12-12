
from app.database import SessionLocal
from app.models import Department, ConcernCategory, RoutingRule


# These categories and department names match the AI engine's
# dataset/mappings/department_mapping.json.
CATEGORY_DATA = [
    {
        "code": "ACADEMIC_ADVISING",
        "label": "Academic Advising",
        "description": "Attendance shortage, course registration, academic advising, subject selection and academic progress.",
        "department": "Academic Office",
    },
    {
        "code": "LEARNING_SUPPORT",
        "label": "Learning Support",
        "description": "Difficulty understanding subjects, learning assistance and study guidance.",
        "department": "Learning Support Centre",
    },
    {
        "code": "FINANCIAL_AID",
        "label": "Financial Aid",
        "description": "Scholarship delay, applications, eligibility and financial aid status.",
        "department": "Scholarship Office",
    },
    {
        "code": "ACCOUNTS",
        "label": "Accounts",
        "description": "Fee payments, fee receipts, outstanding balances and payment discrepancies.",
        "department": "Accounts Office",
    },
    {
        "code": "EXAMINATION",
        "label": "Examination",
        "description": "Hall tickets, exam registration, results, revaluation and exam timetables.",
        "department": "Examination Cell",
    },
    {
        "code": "ADMINISTRATION",
        "label": "Administration",
        "description": "Bonafide certificates, ID cards, official documents and student records.",
        "department": "Administrative Office",
    },
    {
        "code": "HOSTEL_SUPPORT",
        "label": "Hostel Support",
        "description": "Hostel maintenance, room allocation and residential facilities.",
        "department": "Hostel Office",
    },
    {
        "code": "TRANSPORT",
        "label": "Transport",
        "description": "Bus timings, route issues, bus passes and transport facilities.",
        "department": "Transport Office",
    },
    {
        "code": "WELLBEING_SUPPORT",
        "label": "Wellbeing Support",
        "description": "Requests for emotional support and personal wellbeing assistance.",
        "department": "Counselling Centre",
    },
]


def seed_database():
    db = SessionLocal()

    try:
        for item in CATEGORY_DATA:

            # Create department if it does not exist.
            department = (
                db.query(Department)
                .filter(Department.name == item["department"])
                .first()
            )

            if not department:
                department = Department(
                    name=item["department"],
                    is_active=True,
                )
                db.add(department)
                db.flush()

            # Create category if it does not exist.
            category = (
                db.query(ConcernCategory)
                .filter(ConcernCategory.code == item["code"])
                .first()
            )

            if not category:
                category = ConcernCategory(
                    code=item["code"],
                    label=item["label"],
                    description=item["description"],
                    is_active=True,
                )
                db.add(category)
                db.flush()

            # Create routing rule if it does not exist.
            rule = (
                db.query(RoutingRule)
                .filter(
                    RoutingRule.category_id == category.id,
                    RoutingRule.department_id == department.id,
                )
                .first()
            )

            if not rule:
                rule = RoutingRule(
                    category_id=category.id,
                    department_id=department.id,
                    priority_policy="HUMAN_REVIEW"
                    if item["code"] == "WELLBEING_SUPPORT"
                    else "NORMAL",
                    is_active=True,
                )
                db.add(rule)

        db.commit()
        print("Departments, categories and routing rules seeded successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
