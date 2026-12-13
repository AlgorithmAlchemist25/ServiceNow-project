"""Database-backed administrator APIs for users, routing, tickets, and reporting."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_staff_profile_for_user, require_roles
from app.models import (
    ConcernCategory,
    Department,
    Feedback,
    RoutingRule,
    StaffProfile,
    Ticket,
    TicketHistory,
    User,
)

router = APIRouter(prefix="/api/admin", tags=["Administration"])
ALLOWED_STATUSES = {
    "SUBMITTED", "IN_PROGRESS", "WAITING_FOR_STUDENT", "RESOLVED", "REJECTED",
}
TRANSITIONS = {
    "SUBMITTED": {"IN_PROGRESS", "REJECTED"},
    "IN_PROGRESS": {"WAITING_FOR_STUDENT", "RESOLVED", "REJECTED"},
    "WAITING_FOR_STUDENT": {"IN_PROGRESS", "RESOLVED", "REJECTED"},
    "RESOLVED": set(),
    "REJECTED": set(),
}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ActiveUpdate(StrictModel):
    is_active: bool


class DepartmentCreate(StrictModel):
    name: str = Field(min_length=2, max_length=150)
    contact_details: str | None = Field(default=None, max_length=500)
    office_hours: str | None = Field(default=None, max_length=2000)
    is_active: bool = True


class DepartmentUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    contact_details: str | None = Field(default=None, max_length=500)
    office_hours: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class CategoryCreate(StrictModel):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,63}$")
    label: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool = True


class CategoryUpdate(StrictModel):
    label: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class RoutingRuleCreate(StrictModel):
    category_id: int = Field(gt=0)
    department_id: int = Field(gt=0)
    priority_policy: str = "NORMAL"
    escalation_config: dict | None = None
    is_active: bool = True


class RoutingRuleUpdate(StrictModel):
    category_id: int | None = Field(default=None, gt=0)
    department_id: int | None = Field(default=None, gt=0)
    priority_policy: str | None = None
    escalation_config: dict | None = None
    is_active: bool | None = None


class AdminTicketUpdate(StrictModel):
    status: str | None = None
    priority: str | None = None
    assigned_staff_id: int | None = Field(default=None, gt=0)
    note: str | None = Field(default=None, max_length=2000)


def _commit(db: Session, detail: str = "The requested change conflicts with existing data.") -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=detail) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save the requested change.") from exc


def _page(offset: int, limit: int) -> None:
    if offset < 0 or not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="offset must be non-negative and limit must be between 1 and 100.")


def _user_summary(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "university_identifier": user.university_identifier,
        "role": user.role,
        "is_active": user.is_active,
        "is_identity_verified": user.is_identity_verified,
    }


@router.get("/users")
def list_users(
    role: str | None = None,
    active: bool | None = None,
    q: str | None = Query(default=None, max_length=150),
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _page(offset, limit)
    query = db.query(User)
    if role:
        role_value = role.strip().upper()
        if role_value not in {"STUDENT", "STAFF", "ADMIN"}:
            raise HTTPException(status_code=422, detail="Invalid user role filter.")
        query = query.filter(User.role == role_value)
    if active is not None:
        query = query.filter(User.is_active.is_(active))
    if q and q.strip():
        term = f"%{q.strip().lower()}%"
        query = query.filter(or_(func.lower(User.email).like(term), func.lower(User.full_name).like(term), func.lower(User.university_identifier).like(term)))
    total = query.count()
    rows = query.order_by(User.full_name.asc(), User.email.asc()).offset(offset).limit(limit).all()
    return {"items": [_user_summary(item) for item in rows], "total": total, "offset": offset, "limit": limit}


@router.patch("/users/{user_id}")
def update_user_active(
    user_id: UUID,
    payload: ActiveUpdate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).with_for_update().first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.id == current_user.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="Administrators cannot deactivate their own account.")
    user.is_active = payload.is_active
    _commit(db)
    return _user_summary(user)


@router.get("/staff")
def list_staff(
    q: str | None = Query(default=None, max_length=150),
    department_id: int | None = Query(default=None, gt=0),
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _page(offset, limit)
    query = db.query(StaffProfile, User, Department).join(User, StaffProfile.user_id == User.id).join(Department, StaffProfile.department_id == Department.id).filter(User.role == "STAFF")
    if department_id is not None:
        query = query.filter(StaffProfile.department_id == department_id)
    if q and q.strip():
        term = f"%{q.strip().lower()}%"
        query = query.filter(or_(func.lower(User.email).like(term), func.lower(User.full_name).like(term), func.lower(Department.name).like(term)))
    total = query.count()
    rows = query.order_by(Department.name.asc(), User.full_name.asc()).offset(offset).limit(limit).all()
    return {"items": [{"staff_profile_id": profile.id, "user": _user_summary(user), "department_id": department.id, "department_name": department.name, "is_available": profile.is_available} for profile, user, department in rows], "total": total, "offset": offset, "limit": limit}


@router.patch("/staff/{profile_id}")
def update_staff_profile(
    profile_id: int,
    department_id: int | None = Query(default=None, gt=0),
    is_available: bool | None = None,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    profile = db.query(StaffProfile).filter(StaffProfile.id == profile_id).with_for_update().first()
    if profile is None:
        raise HTTPException(status_code=404, detail="Staff profile not found.")
    if department_id is not None:
        department = db.query(Department).filter(Department.id == department_id, Department.is_active.is_(True)).first()
        if department is None:
            raise HTTPException(status_code=404, detail="Active department not found.")
        profile.department_id = department.id
    if is_available is not None:
        profile.is_available = is_available
    _commit(db)
    user = db.query(User).filter(User.id == profile.user_id).first()
    department = db.query(Department).filter(Department.id == profile.department_id).first()
    return {"staff_profile_id": profile.id, "user": _user_summary(user), "department_id": department.id, "department_name": department.name, "is_available": profile.is_available}


@router.get("/departments")
def list_departments(
    include_inactive: bool = False,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    query = db.query(Department)
    if not include_inactive:
        query = query.filter(Department.is_active.is_(True))
    return [{"id": row.id, "name": row.name, "contact_details": row.contact_details, "office_hours": row.office_hours, "is_active": row.is_active} for row in query.order_by(Department.name).all()]


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, current_user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    row = Department(name=payload.name.strip(), contact_details=payload.contact_details, office_hours=payload.office_hours, is_active=payload.is_active)
    db.add(row)
    _commit(db, "A department with that name already exists.")
    return {"id": row.id, "name": row.name, "contact_details": row.contact_details, "office_hours": row.office_hours, "is_active": row.is_active}


@router.patch("/departments/{department_id}")
def update_department(department_id: int, payload: DepartmentUpdate, current_user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    row = db.query(Department).filter(Department.id == department_id).with_for_update().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Department not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key == "name" and value is not None:
            value = value.strip()
        setattr(row, key, value)
    _commit(db, "A department with that name already exists.")
    return {"id": row.id, "name": row.name, "contact_details": row.contact_details, "office_hours": row.office_hours, "is_active": row.is_active}


@router.get("/categories")
def list_categories(include_inactive: bool = False, current_user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    query = db.query(ConcernCategory)
    if not include_inactive:
        query = query.filter(ConcernCategory.is_active.is_(True))
    rows = query.order_by(ConcernCategory.code).all()
    rules = db.query(RoutingRule, Department).join(Department, RoutingRule.department_id == Department.id).filter(RoutingRule.is_active.is_(True)).all()
    department_by_category = {rule.category_id: {"id": department.id, "name": department.name} for rule, department in rules}
    return [{"id": row.id, "code": row.code, "label": row.label, "description": row.description, "is_active": row.is_active, "department": department_by_category.get(row.id)} for row in rows]


@router.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, current_user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    row = ConcernCategory(code=payload.code.strip().upper(), label=payload.label.strip(), description=payload.description, is_active=payload.is_active)
    db.add(row)
    _commit(db, "A category with that code already exists.")
    return {"id": row.id, "code": row.code, "label": row.label, "description": row.description, "is_active": row.is_active}


@router.patch("/categories/{category_id}")
def update_category(category_id: int, payload: CategoryUpdate, current_user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    row = db.query(ConcernCategory).filter(ConcernCategory.id == category_id).with_for_update().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Category not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value.strip() if key == "label" and value is not None else value)
    _commit(db)
    return {"id": row.id, "code": row.code, "label": row.label, "description": row.description, "is_active": row.is_active}


def _routing_summary(rule: RoutingRule, category: ConcernCategory, department: Department) -> dict:
    return {"id": rule.id, "category_id": category.id, "category_code": category.code, "category_label": category.label, "department_id": department.id, "department_name": department.name, "priority_policy": rule.priority_policy, "escalation_config": rule.escalation_config, "is_active": rule.is_active}


def _validate_rule_target(db: Session, category_id: int, department_id: int) -> tuple[ConcernCategory, Department]:
    category = db.query(ConcernCategory).filter(ConcernCategory.id == category_id, ConcernCategory.is_active.is_(True)).first()
    department = db.query(Department).filter(Department.id == department_id, Department.is_active.is_(True)).first()
    if category is None or department is None:
        raise HTTPException(status_code=422, detail="Routing rules must reference active categories and departments.")
    return category, department


@router.get("/routing-rules")
def list_routing_rules(include_inactive: bool = False, current_user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    query = db.query(RoutingRule, ConcernCategory, Department).join(ConcernCategory, RoutingRule.category_id == ConcernCategory.id).join(Department, RoutingRule.department_id == Department.id)
    if not include_inactive:
        query = query.filter(RoutingRule.is_active.is_(True))
    return [_routing_summary(rule, category, department) for rule, category, department in query.order_by(RoutingRule.id).all()]


@router.post("/routing-rules", status_code=status.HTTP_201_CREATED)
def create_routing_rule(payload: RoutingRuleCreate, current_user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    policy = payload.priority_policy.strip().upper()
    if policy not in {"NORMAL", "HIGH", "LOW", "HUMAN_REVIEW"}:
        raise HTTPException(status_code=422, detail="Invalid priority policy.")
    category, department = _validate_rule_target(db, payload.category_id, payload.department_id)
    if payload.is_active:
        db.query(RoutingRule).filter(RoutingRule.category_id == category.id, RoutingRule.is_active.is_(True)).update({RoutingRule.is_active: False}, synchronize_session=False)
    row = RoutingRule(category_id=category.id, department_id=department.id, priority_policy=policy, escalation_config=payload.escalation_config, is_active=payload.is_active)
    db.add(row)
    _commit(db)
    return _routing_summary(row, category, department)


@router.patch("/routing-rules/{rule_id}")
def update_routing_rule(rule_id: int, payload: RoutingRuleUpdate, current_user: User = Depends(require_roles("ADMIN")), db: Session = Depends(get_db)):
    row = db.query(RoutingRule).filter(RoutingRule.id == rule_id).with_for_update().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Routing rule not found.")
    values = payload.model_dump(exclude_unset=True)
    category_id = values.get("category_id", row.category_id)
    department_id = values.get("department_id", row.department_id)
    category, department = _validate_rule_target(db, category_id, department_id)
    policy = values.get("priority_policy", row.priority_policy)
    if policy is not None:
        policy = policy.strip().upper()
        if policy not in {"NORMAL", "HIGH", "LOW", "HUMAN_REVIEW"}:
            raise HTTPException(status_code=422, detail="Invalid priority policy.")
        row.priority_policy = policy
    row.category_id = category.id
    row.department_id = department.id
    if "escalation_config" in values:
        row.escalation_config = values["escalation_config"]
    if "is_active" in values and values["is_active"]:
        db.query(RoutingRule).filter(RoutingRule.category_id == category.id, RoutingRule.id != row.id, RoutingRule.is_active.is_(True)).update({RoutingRule.is_active: False}, synchronize_session=False)
    if "is_active" in values and values["is_active"] is not None:
        row.is_active = values["is_active"]
    _commit(db)
    return _routing_summary(row, category, department)


@router.get("/tickets")
def list_all_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = None,
    department_id: int | None = Query(default=None, gt=0),
    q: str | None = Query(default=None, max_length=150),
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _page(offset, limit)
    query = db.query(Ticket, ConcernCategory, Department, User).join(ConcernCategory, Ticket.category_id == ConcernCategory.id).outerjoin(Department, Ticket.department_id == Department.id).join(User, Ticket.student_id == User.id)
    if status_filter:
        if status_filter.strip().upper() not in ALLOWED_STATUSES:
            raise HTTPException(status_code=422, detail="Invalid ticket status filter.")
        query = query.filter(Ticket.status == status_filter.strip().upper())
    if priority:
        if priority.strip().upper() not in {"LOW", "NORMAL", "HIGH", "URGENT"}:
            raise HTTPException(status_code=422, detail="Invalid priority filter.")
        query = query.filter(Ticket.priority == priority.strip().upper())
    if department_id is not None:
        query = query.filter(Ticket.department_id == department_id)
    if q and q.strip():
        term = f"%{q.strip().lower()}%"
        query = query.filter(or_(func.lower(Ticket.ticket_number).like(term), func.lower(User.full_name).like(term), func.lower(User.email).like(term), func.lower(Ticket.description).like(term)))
    total = query.count()
    rows = query.order_by(Ticket.created_at.desc()).offset(offset).limit(limit).all()
    return {"items": [{"ticket_id": str(ticket.id), "ticket_number": ticket.ticket_number, "student_id": str(student.id), "student_name": student.full_name, "student_email": student.email, "description": ticket.description, "category": category.code, "department_id": ticket.department_id, "department_name": department.name if department else None, "assigned_staff_id": ticket.assigned_staff_id, "priority": ticket.priority, "status": ticket.status, "created_at": ticket.created_at.isoformat() if ticket.created_at else None} for ticket, category, department, student in rows], "total": total, "offset": offset, "limit": limit}


@router.patch("/tickets/{ticket_id}")
def update_ticket(
    ticket_id: UUID,
    payload: AdminTicketUpdate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).with_for_update().first()
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    values = payload.model_dump(exclude_unset=True)
    if "priority" in values and values["priority"] is not None:
        priority = values["priority"].strip().upper()
        if priority not in {"LOW", "NORMAL", "HIGH", "URGENT"}:
            raise HTTPException(status_code=422, detail="Invalid ticket priority.")
        ticket.priority = priority
    if "assigned_staff_id" in values:
        target_id = values["assigned_staff_id"]
        target = None
        if target_id is not None:
            target = db.query(StaffProfile, User).join(User, StaffProfile.user_id == User.id).filter(StaffProfile.id == target_id, StaffProfile.is_available.is_(True), User.is_active.is_(True), StaffProfile.department_id == ticket.department_id).first()
            if target is None:
                raise HTTPException(status_code=422, detail="Available staff must be active and belong to the ticket department.")
        previous = ticket.assigned_staff_id
        ticket.assigned_staff_id = target_id
        if previous != target_id:
            db.add(TicketHistory(ticket_id=ticket.id, actor_user_id=current_user.id, previous_state=str(previous) if previous is not None else "UNASSIGNED", new_state=str(target_id) if target_id is not None else "UNASSIGNED", note="Ticket assignment changed by an administrator.", is_internal=True))
    if "status" in values and values["status"] is not None:
        next_status = values["status"].strip().upper()
        if next_status not in ALLOWED_STATUSES:
            raise HTTPException(status_code=422, detail="Invalid ticket status.")
        if next_status != ticket.status:
            if next_status not in TRANSITIONS.get(ticket.status, set()):
                raise HTTPException(status_code=409, detail=f"Cannot change status from {ticket.status} to {next_status}.")
            if next_status == "RESOLVED" and not (values.get("note") or "").strip():
                raise HTTPException(status_code=422, detail="A resolution note is required.")
            previous = ticket.status
            ticket.status = next_status
            db.add(TicketHistory(ticket_id=ticket.id, actor_user_id=current_user.id, previous_state=previous, new_state=next_status, note=(values.get("note") or f"Status changed to {next_status}.").strip(), is_internal=True))
    _commit(db)
    return {"ticket_id": str(ticket.id), "ticket_number": ticket.ticket_number, "status": ticket.status, "priority": ticket.priority, "assigned_staff_id": ticket.assigned_staff_id}


@router.get("/feedback")
def list_feedback(
    rating: int | None = Query(default=None, ge=1, le=5),
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    _page(offset, limit)
    query = db.query(Feedback, Ticket, User).join(Ticket, Feedback.ticket_id == Ticket.id).join(User, Ticket.student_id == User.id)
    if rating is not None:
        query = query.filter(Feedback.rating == rating)
    total = query.count()
    rows = query.order_by(Feedback.submitted_at.desc()).offset(offset).limit(limit).all()
    return {"items": [{"id": feedback.id, "ticket_id": str(ticket.id), "ticket_number": ticket.ticket_number, "student_name": student.full_name, "rating": feedback.rating, "feedback_text": feedback.feedback_text, "submitted_at": feedback.submitted_at.isoformat() if feedback.submitted_at else None} for feedback, ticket, student in rows], "total": total, "offset": offset, "limit": limit}


@router.get("/analytics")
def get_analytics(
    days: int = Query(default=28, ge=1, le=365),
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    recent = Ticket.created_at >= since
    total = db.query(func.count(Ticket.id)).filter(recent).scalar() or 0
    resolved = db.query(func.count(Ticket.id)).filter(recent, Ticket.status == "RESOLVED").scalar() or 0
    status_rows = db.query(Ticket.status, func.count(Ticket.id)).filter(recent).group_by(Ticket.status).all()
    category_rows = db.query(ConcernCategory.code, ConcernCategory.label, func.count(Ticket.id)).join(Ticket, Ticket.category_id == ConcernCategory.id).filter(recent).group_by(ConcernCategory.code, ConcernCategory.label).all()
    department_rows = db.query(Department.id, Department.name, func.count(Ticket.id)).join(Ticket, Ticket.department_id == Department.id).filter(recent).group_by(Department.id, Department.name).all()
    resolution_times = db.query(Ticket.created_at, Ticket.updated_at).filter(recent, Ticket.status == "RESOLVED", Ticket.updated_at >= Ticket.created_at).all()
    hours = sorted(max(0.0, (updated - created).total_seconds() / 3600) for created, updated in resolution_times if updated and created)
    median_resolution_hours = None
    if hours:
        middle = len(hours) // 2
        median_resolution_hours = hours[middle] if len(hours) % 2 else (hours[middle - 1] + hours[middle]) / 2
    return {
        "period_days": days,
        "total_tickets": total,
        "resolved_tickets": resolved,
        "status_counts": {name: count for name, count in status_rows},
        "category_counts": [{"code": code, "label": label, "count": count} for code, label, count in category_rows],
        "department_counts": [{"id": department_id, "name": name, "count": count} for department_id, name, count in department_rows],
        "median_resolution_hours": median_resolution_hours,
    }
