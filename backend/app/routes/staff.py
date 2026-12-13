from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_staff_profile_for_user, require_roles
from app.models import (
    User,
    StaffProfile,
    Ticket,
    ConcernCategory,
    Department,
    TicketHistory,
    TicketMessage,
    Attachment,
)
from app.services.supabase_storage import (
    StorageConfigurationError,
    supabase,
    STORAGE_BUCKET,
)


router = APIRouter(
    prefix="/api/staff",
    tags=["Staff"]
)


class TicketAssignmentRequest(BaseModel):
    assigned_staff_id: int = Field(gt=0)


class TicketStatusUpdateRequest(BaseModel):
    status: str
    note: str | None = None


class TicketMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    is_internal: bool = True


def _enforce_staff_assigned_access(
    current_user: User,
    ticket: Ticket,
    db: Session,
    action_label: str,
) -> None:
    """Enforce that STAFF can only operate on tickets assigned to them; ADMIN bypasses."""
    if current_user.role == "STAFF":
        staff_profile = get_staff_profile_for_user(current_user, db)
        if ticket.department_id != staff_profile.department_id:
            raise HTTPException(
                status_code=403,
                detail=f"You can only {action_label} tickets in your current department."
            )
        if ticket.assigned_staff_id != staff_profile.id:
            raise HTTPException(
                status_code=403,
                detail=f"You can only {action_label} tickets assigned to you."
            )


# --------------------------------------------------
# 1. GET STAFF TICKET QUEUE
# --------------------------------------------------

@router.get("/me")
def get_staff_profile(
    current_user: User = Depends(require_roles("STAFF")),
    db: Session = Depends(get_db),
):
    profile = get_staff_profile_for_user(current_user, db)
    department = db.query(Department).filter(Department.id == profile.department_id).first()
    return {
        "user": {"id": str(current_user.id), "email": current_user.email, "full_name": current_user.full_name, "role": current_user.role},
        "staff_profile_id": profile.id,
        "department": {"id": department.id, "name": department.name} if department else None,
        "is_available": profile.is_available,
    }


@router.get("/tickets")
def get_staff_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = None,
    q: str | None = Query(default=None, max_length=150),
    assigned: bool | None = None,
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(require_roles("STAFF", "ADMIN")),
    db: Session = Depends(get_db),
):
    if offset < 0 or not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination values.")
    query = (
        db.query(Ticket, ConcernCategory, Department, User)
        .join(ConcernCategory, Ticket.category_id == ConcernCategory.id)
        .outerjoin(Department, Ticket.department_id == Department.id)
        .join(User, Ticket.student_id == User.id)
    )
    if current_user.role == "STAFF":
        profile = get_staff_profile_for_user(current_user, db)
        query = query.filter(Ticket.department_id == profile.department_id)
        if assigned is True:
            query = query.filter(Ticket.assigned_staff_id == profile.id)
        elif assigned is False:
            query = query.filter(Ticket.assigned_staff_id.is_(None))
    elif assigned is not None:
        query = query.filter(Ticket.assigned_staff_id.is_not(None) if assigned else Ticket.assigned_staff_id.is_(None))
    if status_filter:
        value = status_filter.strip().upper()
        if value not in {"SUBMITTED", "IN_PROGRESS", "WAITING_FOR_STUDENT", "RESOLVED", "REJECTED"}:
            raise HTTPException(status_code=422, detail="Invalid ticket status filter.")
        query = query.filter(Ticket.status == value)
    if priority:
        value = priority.strip().upper()
        if value not in {"LOW", "NORMAL", "HIGH", "URGENT"}:
            raise HTTPException(status_code=422, detail="Invalid ticket priority filter.")
        query = query.filter(Ticket.priority == value)
    if q and q.strip():
        term = f"%{q.strip().lower()}%"
        query = query.filter(or_(func.lower(Ticket.ticket_number).like(term), func.lower(User.full_name).like(term), func.lower(User.email).like(term), func.lower(Ticket.description).like(term)))
    total = query.count()
    results = query.order_by(Ticket.created_at.desc()).offset(offset).limit(limit).all()
    items = [{
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "student_id": str(ticket.student_id),
        "student_name": student.full_name,
        "student_email": student.email,
        "description": ticket.description,
        "category": category.code,
        "category_label": category.label,
        "department_id": ticket.department_id,
        "department_name": department.name if department else None,
        "assigned_staff_id": ticket.assigned_staff_id,
        "priority": ticket.priority,
        "status": ticket.status,
        "ai_confidence": ticket.ai_confidence,
        "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
    } for ticket, category, department, student in results]
    return {"items": items, "total": total, "offset": offset, "limit": limit}


@router.post("/tickets/{ticket_id}/claim", status_code=status.HTTP_200_OK)
def claim_ticket(
    ticket_id: UUID,
    current_user: User = Depends(require_roles("STAFF")),
    db: Session = Depends(get_db),
):
    """Atomically claim an unassigned ticket in the staff member's department."""
    profile = get_staff_profile_for_user(current_user, db)
    if not profile.is_available or not current_user.is_active:
        raise HTTPException(status_code=403, detail="This staff account is not available to claim tickets.")
    statement = update(Ticket).where(
        Ticket.id == ticket_id,
        Ticket.department_id == profile.department_id,
        Ticket.assigned_staff_id.is_(None),
    ).values(assigned_staff_id=profile.id, updated_at=func.now())
    result = db.execute(statement)
    if result.rowcount != 1:
        db.rollback()
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if ticket is None:
            raise HTTPException(status_code=404, detail="Ticket not found.")
        if ticket.department_id != profile.department_id:
            raise HTTPException(status_code=403, detail="You cannot claim tickets outside your department.")
        raise HTTPException(status_code=409, detail="This ticket has already been claimed or is no longer available.")
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    db.add(TicketHistory(
        ticket_id=ticket.id,
        actor_user_id=current_user.id,
        previous_state="UNASSIGNED",
        new_state=str(profile.id),
        note=f"Ticket claimed by staff profile {profile.id}.",
        is_internal=True,
    ))
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not claim ticket.") from exc
    return {"ticket_id": str(ticket.id), "ticket_number": ticket.ticket_number, "assigned_staff_id": profile.id, "status": ticket.status}


# --------------------------------------------------
# 2. PATCH ASSIGN TICKET TO STAFF
# --------------------------------------------------

@router.patch("/tickets/{ticket_id}/assign")
def assign_ticket(
    ticket_id: UUID,
    payload: TicketAssignmentRequest,
    current_user: User = Depends(require_roles("STAFF", "ADMIN")),
    db: Session = Depends(get_db)
):
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    requester_profile = None
    if current_user.role == "STAFF":
        requester_profile = get_staff_profile_for_user(current_user, db)
        if payload.assigned_staff_id != requester_profile.id:
            raise HTTPException(status_code=403, detail="Staff may claim tickets only for themselves.")
        if ticket.assigned_staff_id not in {None, requester_profile.id}:
            raise HTTPException(status_code=409, detail="This ticket is already assigned to another staff member.")
        if ticket.department_id != requester_profile.department_id:
            raise HTTPException(
                status_code=403,
                detail="You cannot assign tickets outside your department."
            )

    target_row = (
        db.query(StaffProfile, User)
        .join(User, StaffProfile.user_id == User.id)
        .filter(
            StaffProfile.id == payload.assigned_staff_id,
            StaffProfile.is_available.is_(True),
            User.is_active.is_(True),
        )
        .first()
    )

    if not target_row:
        raise HTTPException(
            status_code=404,
            detail="Available active staff member not found."
        )

    target_staff, _ = target_row

    if target_staff.department_id != ticket.department_id:
        raise HTTPException(
            status_code=400,
            detail="The selected staff member does not belong to this ticket's department."
        )

    previous_staff_id = ticket.assigned_staff_id
    if requester_profile is not None and previous_staff_id is None:
        claimed = db.execute(update(Ticket).where(
            Ticket.id == ticket.id,
            Ticket.assigned_staff_id.is_(None),
            Ticket.department_id == requester_profile.department_id,
        ).values(assigned_staff_id=target_staff.id, updated_at=func.now()))
        if claimed.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="This ticket has already been claimed.")
    else:
        ticket.assigned_staff_id = target_staff.id

    history = TicketHistory(
        ticket_id=ticket.id,
        actor_user_id=current_user.id,
        previous_state=(
            str(previous_staff_id)
            if previous_staff_id is not None
            else "UNASSIGNED"
        ),
        new_state=str(target_staff.id),
        note=f"Ticket assigned to staff profile {target_staff.id}.",
        is_internal=True,
    )

    db.add(history)

    try:
        db.commit()
        db.refresh(ticket)
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not assign ticket."
        ) from exc

    return {
        "message": "Ticket assigned successfully.",
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "previous_staff_id": previous_staff_id,
        "assigned_staff_id": ticket.assigned_staff_id,
        "assigned_department_id": target_staff.department_id
    }


# --------------------------------------------------
# 3. PATCH UPDATE TICKET STATUS
# --------------------------------------------------

@router.patch("/tickets/{ticket_id}/status")
def update_ticket_status(
    ticket_id: UUID,
    payload: TicketStatusUpdateRequest,
    current_user: User = Depends(require_roles("STAFF", "ADMIN")),
    db: Session = Depends(get_db)
):
    allowed_transitions = {
        "SUBMITTED": {"IN_PROGRESS", "REJECTED"},
        "IN_PROGRESS": {"WAITING_FOR_STUDENT", "RESOLVED", "REJECTED"},
        "WAITING_FOR_STUDENT": {"IN_PROGRESS", "RESOLVED", "REJECTED"},
        "RESOLVED": set(),
        "REJECTED": set(),
    }

    new_status = payload.status.strip().upper()
    if new_status not in allowed_transitions:
        raise HTTPException(
            status_code=400,
            detail="Invalid ticket status."
        )

    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).with_for_update().first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    _enforce_staff_assigned_access(current_user, ticket, db, "update")

    previous_status = ticket.status
    if new_status not in allowed_transitions.get(previous_status, set()):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot change status from {previous_status} to {new_status}."
        )

    if new_status == "RESOLVED" and not (payload.note or "").strip():
        raise HTTPException(status_code=422, detail="A resolution note is required.")

    ticket.status = new_status

    history = TicketHistory(
        ticket_id=ticket.id,
        actor_user_id=current_user.id,
        previous_state=previous_status,
        new_state=new_status,
        note=payload.note or f"Status changed to {new_status}.",
        is_internal=True,
    )

    db.add(history)

    try:
        db.commit()
        db.refresh(ticket)
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update ticket status."
        ) from exc

    return {
        "message": "Ticket status updated successfully.",
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "previous_status": previous_status,
        "new_status": ticket.status
    }


# --------------------------------------------------
# 4. GET INDIVIDUAL STAFF TICKET DETAILS
# --------------------------------------------------

@router.get("/tickets/{ticket_id}")
def get_staff_ticket_details(
    ticket_id: UUID,
    current_user: User = Depends(require_roles("STAFF", "ADMIN")),
    db: Session = Depends(get_db)
):
    result = (
        db.query(Ticket, ConcernCategory, Department, User)
        .join(
            ConcernCategory,
            Ticket.category_id == ConcernCategory.id
        )
        .outerjoin(
            Department,
            Ticket.department_id == Department.id
        )
        .join(
            User,
            Ticket.student_id == User.id
        )
        .filter(Ticket.id == ticket_id)
        .first()
    )

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    ticket, category, department, student = result
    _enforce_staff_assigned_access(current_user, ticket, db, "view")

    assigned_staff = None
    if ticket.assigned_staff_id is not None:
        assigned_profile = db.query(StaffProfile).filter(
            StaffProfile.id == ticket.assigned_staff_id
        ).first()

        if assigned_profile:
            assigned_user = db.query(User).filter(
                User.id == assigned_profile.user_id
            ).first()

            if assigned_user:
                assigned_staff = {
                    "staff_profile_id": assigned_profile.id,
                    "user_id": str(assigned_user.id),
                    "name": assigned_user.full_name,
                    "email": assigned_user.email
                }

    history_records = db.query(TicketHistory).filter(
        TicketHistory.ticket_id == ticket.id
    ).order_by(
        TicketHistory.created_at.asc()
    ).all()

    history = [
        {
            "previous_state": record.previous_state,
            "new_state": record.new_state,
            "note": record.note,
            "is_internal": record.is_internal,
            "created_at": (
                record.created_at.isoformat()
                if record.created_at else None
            )
        }
        for record in history_records
    ]

    message_records = (
        db.query(TicketMessage, User)
        .join(
            User,
            TicketMessage.sender_id == User.id
        )
        .filter(TicketMessage.ticket_id == ticket.id)
        .order_by(TicketMessage.created_at.asc())
        .all()
    )

    messages = [
        {
            "message_id": message.id,
            "sender_id": str(message.sender_id),
            "sender_name": sender.full_name,
            "sender_role": sender.role,
            "message": message.message,
            "is_internal": message.is_internal,
            "created_at": (
                message.created_at.isoformat()
                if message.created_at else None
            )
        }
        for message, sender in message_records
    ]

    attachment_records = db.query(Attachment).filter(
        Attachment.ticket_id == ticket.id
    ).order_by(
        Attachment.created_at.asc()
    ).all()

    attachments = [
        {
            "attachment_id": attachment.id,
            "uploaded_by": str(attachment.uploaded_by),
            "file_name": attachment.file_name,
            "file_type": attachment.file_type,
            "file_size": attachment.file_size,
            "created_at": (
                attachment.created_at.isoformat()
                if attachment.created_at else None
            )
        }
        for attachment in attachment_records
    ]

    return {
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "student": {
            "student_id": str(student.id),
            "name": student.full_name,
            "email": student.email,
            "university_identifier": student.university_identifier
        },
        "description": ticket.description,
        "category": {
            "category_id": category.id,
            "code": category.code
        },
        "department": {
            "department_id": department.id,
            "name": department.name
        } if department else None,
        "assigned_staff": assigned_staff,
        "priority": ticket.priority,
        "status": ticket.status,
        "ai_confidence": ticket.ai_confidence,
        "created_at": (
            ticket.created_at.isoformat()
            if ticket.created_at else None
        ),
        "updated_at": (
            ticket.updated_at.isoformat()
            if ticket.updated_at else None
        ),
        "history": history,
        "messages": messages,
        "attachments": attachments
    }


# --------------------------------------------------
# 5. GET TICKET MESSAGES
# --------------------------------------------------

@router.get("/tickets/{ticket_id}/messages")
def get_ticket_messages(
    ticket_id: UUID,
    current_user: User = Depends(require_roles("STAFF", "ADMIN")),
    db: Session = Depends(get_db)
):
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    _enforce_staff_assigned_access(current_user, ticket, db, "access messages of")

    results = (
        db.query(TicketMessage, User)
        .join(User, TicketMessage.sender_id == User.id)
        .filter(TicketMessage.ticket_id == ticket.id)
        .order_by(TicketMessage.created_at.asc())
        .all()
    )

    return {
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "messages": [
            {
                "message_id": message.id,
                "sender_id": str(message.sender_id),
                "sender_name": sender.full_name,
                "sender_role": sender.role,
                "message": message.message,
                "is_internal": message.is_internal,
                "visibility": (
                    "INTERNAL" if message.is_internal else "PUBLIC"
                ),
                "created_at": (
                    message.created_at.isoformat()
                    if message.created_at else None
                )
            }
            for message, sender in results
        ]
    }


# --------------------------------------------------
# 6. POST TICKET MESSAGE
# --------------------------------------------------

@router.post("/tickets/{ticket_id}/messages")
def create_ticket_message(
    ticket_id: UUID,
    payload: TicketMessageRequest,
    current_user: User = Depends(require_roles("STAFF", "ADMIN")),
    db: Session = Depends(get_db)
):
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    _enforce_staff_assigned_access(current_user, ticket, db, "message on")

    message_text = payload.message.strip()
    if not message_text:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    new_message = TicketMessage(
        ticket_id=ticket.id,
        sender_id=current_user.id,
        message=message_text,
        is_internal=payload.is_internal
    )

    db.add(new_message)

    try:
        db.commit()
        db.refresh(new_message)
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not send ticket message."
        ) from exc

    return {
        "message": "Ticket message created successfully.",
        "ticket_id": str(ticket.id),
        "message_id": new_message.id,
        "sender_id": str(current_user.id),
        "sender_name": current_user.full_name,
        "message_content": new_message.message,
        "is_internal": new_message.is_internal,
        "visibility": (
            "INTERNAL" if new_message.is_internal else "PUBLIC"
        ),
        "created_at": (
            new_message.created_at.isoformat()
            if new_message.created_at else None
        )
    }


# --------------------------------------------------
# 7. DOWNLOAD TICKET ATTACHMENT
# --------------------------------------------------

@router.get("/tickets/{ticket_id}/attachments/{attachment_id}/download")
def download_ticket_attachment(
    ticket_id: UUID,
    attachment_id: int,
    current_user: User = Depends(require_roles("STAFF", "ADMIN")),
    db: Session = Depends(get_db)
):
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    _enforce_staff_assigned_access(current_user, ticket, db, "download attachments from")

    attachment = db.query(Attachment).filter(
        Attachment.id == attachment_id,
        Attachment.ticket_id == ticket.id
    ).first()

    if not attachment:
        raise HTTPException(
            status_code=404,
            detail="Attachment not found."
        )

    try:
        result = supabase.storage.from_(STORAGE_BUCKET).create_signed_url(
            attachment.storage_path,
            300
        )
        signed_url = result.get("signedURL") or result.get("signedUrl")
        if not signed_url:
            raise RuntimeError("Supabase did not return a signed URL.")
    except StorageConfigurationError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Could not generate attachment download link."
        ) from error

    return {
        "message": "Download link generated successfully.",
        "attachment_id": attachment.id,
        "file_name": attachment.file_name,
        "download_url": signed_url,
        "expires_in_seconds": 300
    }
