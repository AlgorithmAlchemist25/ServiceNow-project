
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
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

from app.services.supabase_storage import supabase, STORAGE_BUCKET


router = APIRouter(
    prefix="/api/staff",
    tags=["Staff"]
)


# --------------------------------------------------
# REQUEST SCHEMAS
# --------------------------------------------------

class TicketAssignmentRequest(BaseModel):
    assigned_staff_id: int = Field(gt=0)


class TicketStatusUpdateRequest(BaseModel):
    status: str
    note: str | None = None

class TicketMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    is_internal: bool = False


# --------------------------------------------------
# HELPER: VERIFY STAFF OR ADMIN
# --------------------------------------------------

def get_active_staff_user(user_id: UUID, db: Session):
    user = db.query(User).filter(
        User.id == user_id,
        User.is_active.is_(True)
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Active user not found."
        )

    if user.role not in ["STAFF", "ADMIN"]:
        raise HTTPException(
            status_code=403,
            detail="Only staff members and admins can access this endpoint."
        )

    return user


# --------------------------------------------------
# 1. GET STAFF TICKET QUEUE
# --------------------------------------------------

@router.get("/tickets")
def get_staff_tickets(
    user_id: UUID,
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    db: Session = Depends(get_db)
):
    user = get_active_staff_user(user_id, db)

    query = (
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
    )

    if user.role == "STAFF":
        staff_profile = db.query(StaffProfile).filter(
            StaffProfile.user_id == user.id
        ).first()

        if not staff_profile:
            raise HTTPException(
                status_code=403,
                detail="Staff profile not found."
            )

        query = query.filter(
            Ticket.department_id == staff_profile.department_id
        )

    if status:
        query = query.filter(
            Ticket.status == status.strip().upper()
        )

    if priority:
        query = query.filter(
            Ticket.priority == priority.strip().upper()
        )

    results = query.order_by(
        Ticket.created_at.desc()
    ).all()

    return [
        {
            "ticket_id": str(ticket.id),
            "ticket_number": ticket.ticket_number,
            "student_id": str(ticket.student_id),
            "student_name": student.full_name,
            "student_email": student.email,
            "description": ticket.description,
            "category": category.code,
            "department_id": ticket.department_id,
            "department_name": (
                department.name if department else None
            ),
            "assigned_staff_id": ticket.assigned_staff_id,
            "priority": ticket.priority,
            "status": ticket.status,
            "ai_confidence": ticket.ai_confidence,
            "created_at": (
                ticket.created_at.isoformat()
                if ticket.created_at else None
            )
        }
        for ticket, category, department, student in results
    ]


# --------------------------------------------------
# 2. PATCH ASSIGN TICKET TO STAFF
# --------------------------------------------------

@router.patch("/tickets/{ticket_id}/assign")
def assign_ticket(
    ticket_id: UUID,
    payload: TicketAssignmentRequest,
    user_id: UUID,
    db: Session = Depends(get_db)
):
    user = get_active_staff_user(user_id, db)

    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    if user.role == "STAFF":
        requester_profile = db.query(StaffProfile).filter(
            StaffProfile.user_id == user.id
        ).first()

        if not requester_profile:
            raise HTTPException(
                status_code=403,
                detail="Staff profile not found."
            )

        if ticket.department_id != requester_profile.department_id:
            raise HTTPException(
                status_code=403,
                detail="You cannot assign tickets outside your department."
            )

    target_staff = db.query(StaffProfile).filter(
        StaffProfile.id == payload.assigned_staff_id,
        StaffProfile.is_available.is_(True)
    ).first()

    if not target_staff:
        raise HTTPException(
            status_code=404,
            detail="Available staff member not found."
        )

    if target_staff.department_id != ticket.department_id:
        raise HTTPException(
            status_code=400,
            detail="The selected staff member does not belong to this ticket's department."
        )

    previous_staff_id = ticket.assigned_staff_id

    ticket.assigned_staff_id = target_staff.id

    history = TicketHistory(
        ticket_id=ticket.id,
        actor_user_id=user.id,
        previous_state=(
            str(previous_staff_id)
            if previous_staff_id is not None
            else "UNASSIGNED"
        ),
        new_state=str(target_staff.id),
        note=f"Ticket assigned to staff profile {target_staff.id}."
    )

    db.add(history)

    try:
        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not assign ticket."
        )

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
    user_id: UUID,
    db: Session = Depends(get_db)
):
    allowed_transitions = {
        "SUBMITTED": ["IN_PROGRESS"],
        "IN_PROGRESS": ["RESOLVED", "REJECTED"],
    }

    new_status = payload.status.strip().upper()

    if new_status not in [
        "SUBMITTED",
        "IN_PROGRESS",
        "RESOLVED",
        "REJECTED"
    ]:
        raise HTTPException(
            status_code=400,
            detail="Invalid ticket status."
        )

    user = get_active_staff_user(user_id, db)

    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).with_for_update().first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    if user.role == "STAFF":
        staff_profile = db.query(StaffProfile).filter(
            StaffProfile.user_id == user.id
        ).first()

        if not staff_profile:
            raise HTTPException(
                status_code=403,
                detail="Staff profile not found."
            )

        if ticket.assigned_staff_id != staff_profile.id:
            raise HTTPException(
                status_code=403,
                detail="You can only update tickets assigned to you."
            )

    previous_status = ticket.status

    if new_status not in allowed_transitions.get(previous_status, []):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot change status from {previous_status} to {new_status}."
        )

    ticket.status = new_status

    history = TicketHistory(
        ticket_id=ticket.id,
        actor_user_id=user.id,
        previous_state=previous_status,
        new_state=new_status,
        note=payload.note or f"Status changed to {new_status}."
    )

    db.add(history)

    try:
        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update ticket status."
        )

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
    user_id: UUID,
    db: Session = Depends(get_db)
):
    user = get_active_staff_user(user_id, db)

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

    # Staff can only view tickets assigned to themselves.
    if user.role == "STAFF":
        staff_profile = db.query(StaffProfile).filter(
            StaffProfile.user_id == user.id
        ).first()

        if not staff_profile:
            raise HTTPException(
                status_code=403,
                detail="Staff profile not found."
            )

        if ticket.assigned_staff_id != staff_profile.id:
            raise HTTPException(
                status_code=403,
                detail="You can only view tickets assigned to you."
            )

    # Assigned staff information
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

    # Ticket history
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
            "created_at": (
                record.created_at.isoformat()
                if record.created_at else None
            )
        }
        for record in history_records
    ]

    # Messages, including internal staff notes.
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

    # Attachment metadata only; storage remains private.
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
    user_id: UUID,
    db: Session = Depends(get_db)
):
    user = get_active_staff_user(user_id, db)

    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    # Staff can only access tickets assigned to them
    if user.role == "STAFF":
        staff_profile = db.query(StaffProfile).filter(
            StaffProfile.user_id == user.id
        ).first()

        if not staff_profile:
            raise HTTPException(
                status_code=403,
                detail="Staff profile not found."
            )

        if ticket.assigned_staff_id != staff_profile.id:
            raise HTTPException(
                status_code=403,
                detail="You can only access messages of tickets assigned to you."
            )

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
    user_id: UUID,
    db: Session = Depends(get_db)
):
    user = get_active_staff_user(user_id, db)

    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    # Staff can only message on tickets assigned to them
    if user.role == "STAFF":
        staff_profile = db.query(StaffProfile).filter(
            StaffProfile.user_id == user.id
        ).first()

        if not staff_profile:
            raise HTTPException(
                status_code=403,
                detail="Staff profile not found."
            )

        if ticket.assigned_staff_id != staff_profile.id:
            raise HTTPException(
                status_code=403,
                detail="You can only message on tickets assigned to you."
            )

    message_text = payload.message.strip()

    if not message_text:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    new_message = TicketMessage(
        ticket_id=ticket.id,
        sender_id=user.id,
        message=message_text,
        is_internal=payload.is_internal
    )

    db.add(new_message)

    try:
        db.commit()
        db.refresh(new_message)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not send ticket message."
        )

    return {
        "message": "Ticket message created successfully.",
        "ticket_id": str(ticket.id),
        "message_id": new_message.id,
        "sender_id": str(user.id),
        "sender_name": user.full_name,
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
    user_id: UUID,
    db: Session = Depends(get_db)
):
    # 1. Verify staff/admin identity.
    user = get_active_staff_user(user_id, db)

    # 2. Find the ticket.
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    # 3. Staff can only access tickets assigned to them.
    if user.role == "STAFF":
        staff_profile = db.query(StaffProfile).filter(
            StaffProfile.user_id == user.id
        ).first()

        if not staff_profile:
            raise HTTPException(
                status_code=403,
                detail="Staff profile not found."
            )

        if ticket.assigned_staff_id != staff_profile.id:
            raise HTTPException(
                status_code=403,
                detail="You can only download attachments from tickets assigned to you."
            )

    # 4. Verify that the attachment belongs to this ticket.
    attachment = db.query(Attachment).filter(
        Attachment.id == attachment_id,
        Attachment.ticket_id == ticket.id
    ).first()

    if not attachment:
        raise HTTPException(
            status_code=404,
            detail="Attachment not found."
        )

    # 5. Generate a temporary signed URL.
    try:
        result = supabase.storage.from_(STORAGE_BUCKET).create_signed_url(
            attachment.storage_path,
            300
        )

        signed_url = result.get("signedURL") or result.get("signedUrl")

        if not signed_url:
            raise RuntimeError("Supabase did not return a signed URL.")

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