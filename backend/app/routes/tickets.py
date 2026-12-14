from uuid import uuid4, UUID
from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    status,
    Header,
    Response,
)

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from pydantic import BaseModel, Field

from app.database import get_db
from app.dependencies.auth import (
    get_current_active_user,
    get_staff_profile_for_user,
    require_roles,
)
from app.models import (
    User,
    Department,
    ConcernCategory,
    RoutingRule,
    Attachment,
    Ticket,
    TicketHistory,
    TicketMessage,
    TicketSubmission,
    Feedback,
)
from app.schemas.ticket import FeedbackCreateRequest, TicketCreateRequest
from app.services.ai_service import ai_service
from app.services.supabase_storage import (
    StorageConfigurationError,
    supabase,
    STORAGE_BUCKET,
)

router = APIRouter(
    prefix="/api/tickets",
    tags=["Ticket Management"]
)


class StudentMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)


MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".docx"
}

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
}


def _get_student_owned_ticket(
    ticket_id: UUID,
    student_id: UUID,
    db: Session,
) -> Ticket:
    """Fetch a ticket and enforce that it belongs to the authenticated student."""
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found."
        )
    if ticket.student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this ticket."
        )
    return ticket


def _format_student_ticket_list(student: User, db: Session, offset: int = 0, limit: int = 50) -> dict:
    query = (
        db.query(Ticket, ConcernCategory, Department)
        .join(ConcernCategory, Ticket.category_id == ConcernCategory.id)
        .outerjoin(Department, Ticket.department_id == Department.id)
        .filter(Ticket.student_id == student.id)
    )
    total = query.count()
    results = query.order_by(Ticket.created_at.desc()).offset(offset).limit(limit).all()
    tickets = [{
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "description": ticket.description,
        "category": category.code,
        "category_label": category.label,
        "department": department.name if department else None,
        "priority": ticket.priority,
        "status": ticket.status,
        "ai_confidence": ticket.ai_confidence,
        "parent_ticket_id": str(ticket.parent_ticket_id) if ticket.parent_ticket_id else None,
        "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
    } for ticket, category, department in results]
    return {
        "student_id": str(student.id),
        "student_name": student.full_name,
        "total_tickets": total,
        "offset": offset,
        "limit": limit,
        "tickets": tickets,
    }


# --------------------------------------------------
# 1. CREATE A TICKET
# --------------------------------------------------

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreateRequest,
    response: Response,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=16, max_length=128),
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    """Create confirmed, linked tickets once per student idempotency key."""
    key = idempotency_key.strip()
    if not payload.confirmed:
        raise HTTPException(status_code=400, detail="Student confirmation is required.")

    existing = db.query(TicketSubmission).filter(
        TicketSubmission.student_id == current_user.id,
        TicketSubmission.idempotency_key == key,
    ).first()
    if existing is not None:
        if existing.original_concern != payload.concern or existing.clarification_answer != payload.clarification_answer:
            raise HTTPException(status_code=409, detail="This confirmation key was already used for a different concern.")
        existing_tickets = db.query(Ticket, ConcernCategory, Department).join(
            ConcernCategory, Ticket.category_id == ConcernCategory.id
        ).outerjoin(Department, Ticket.department_id == Department.id).filter(
            Ticket.submission_id == existing.id
        ).order_by(Ticket.created_at.asc()).all()
        response.status_code = status.HTTP_200_OK
        return _submission_response(existing, existing_tickets)

    from app.routes.concerns import _apply_database_routing
    result = _apply_database_routing(
        ai_service.analyze_concern(payload.concern, payload.clarification_answer), db
    )
    if result.get("needs_clarification") or result.get("status") == "NEEDS_CLARIFICATION":
        raise HTTPException(status_code=409, detail={
            "message": "The concern needs clarification before ticket creation.",
            "clarification_question": result.get("clarification_question"),
        })
    if result.get("status") not in {"SINGLE_CONCERN", "MULTI_CONCERN"}:
        raise HTTPException(status_code=422, detail="This concern cannot be routed to a configured support team.")
    recommendations = result.get("concerns") or []
    expected_routes = {
        (item.get("category"), item.get("department_id"))
        for item in recommendations
    }
    supplied_routes = {
        (route.category, route.department_id)
        for route in payload.confirmed_routes
    }
    if supplied_routes != expected_routes:
        raise HTTPException(
            status_code=409,
            detail="The reviewed support routes have changed. Analyze the concern again before confirming.",
        )

    submission = TicketSubmission(
        student_id=current_user.id,
        idempotency_key=key,
        original_concern=payload.concern,
        clarification_answer=payload.clarification_answer,
        analysis=result,
    )
    created: list[Ticket] = []
    try:
        db.add(submission)
        db.flush()
        description = " ".join(part for part in (payload.concern, payload.clarification_answer) if part).strip()
        for index, recommendation in enumerate(recommendations):
            category = db.query(ConcernCategory).filter(
                ConcernCategory.code == recommendation["category"],
                ConcernCategory.is_active.is_(True),
            ).first()
            expected_department_id = next(
                route.department_id for route in payload.confirmed_routes
                if route.category == recommendation["category"]
            )
            rule = None if category is None else db.query(RoutingRule).filter(
                RoutingRule.category_id == category.id,
                RoutingRule.department_id == expected_department_id,
                RoutingRule.is_active.is_(True),
            ).order_by(RoutingRule.id.asc()).with_for_update().first()
            if category is None or rule is None:
                raise HTTPException(status_code=409, detail="The reviewed support route is no longer active. Analyze the concern again before confirming.")
            department = db.query(Department).filter(
                Department.id == expected_department_id,
                Department.is_active.is_(True),
            ).first()
            if department is None:
                raise HTTPException(status_code=503, detail="The recommended support team is no longer available.")
            ticket = Ticket(
                ticket_number=f"UG-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:8].upper()}",
                student_id=current_user.id,
                category_id=category.id,
                department_id=department.id,
                description=description,
                priority=(
                    rule.priority_policy
                    if rule.priority_policy in {"LOW", "NORMAL", "HIGH"}
                    else "NORMAL"
                ),
                status="SUBMITTED",
                ai_confidence=recommendation.get("confidence"),
                parent_ticket_id=created[0].id if created else None,
                submission_id=submission.id,
            )
            db.add(ticket)
            db.flush()
            db.add(TicketHistory(
                ticket_id=ticket.id,
                actor_user_id=current_user.id,
                previous_state=None,
                new_state="SUBMITTED",
                note="Ticket created after student confirmation.",
                is_internal=False,
            ))
            created.append(ticket)
        db.commit()
        for ticket in created:
            db.refresh(ticket)
        rows = [(ticket, db.query(ConcernCategory).filter(ConcernCategory.id == ticket.category_id).one(), db.query(Department).filter(Department.id == ticket.department_id).one()) for ticket in created]
        return _submission_response(submission, rows)
    except IntegrityError as exc:
        db.rollback()
        existing = db.query(TicketSubmission).filter(
            TicketSubmission.student_id == current_user.id,
            TicketSubmission.idempotency_key == key,
        ).first()
        if existing is not None and existing.original_concern == payload.concern and existing.clarification_answer == payload.clarification_answer:
            rows = db.query(Ticket, ConcernCategory, Department).join(ConcernCategory, Ticket.category_id == ConcernCategory.id).outerjoin(Department, Ticket.department_id == Department.id).filter(Ticket.submission_id == existing.id).order_by(Ticket.created_at.asc()).all()
            response.status_code = status.HTTP_200_OK
            return _submission_response(existing, rows)
        raise HTTPException(status_code=409, detail="A ticket submission conflicts with an existing request.") from exc
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        import logging
        logging.exception("Ticket creation failed")
        raise HTTPException(
            status_code=500,
            detail="Could not create the confirmed ticket submission."
        ) from exc


def _submission_response(submission: TicketSubmission, rows: list[tuple[Ticket, ConcernCategory, Department | None]]) -> dict:
    tickets = [{
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "category": category.code,
        "category_label": category.label,
        "department": department.name if department else None,
        "department_id": department.id if department else None,
        "status": ticket.status,
        "priority": ticket.priority,
        "parent_ticket_id": str(ticket.parent_ticket_id) if ticket.parent_ticket_id else None,
        "ai_confidence": ticket.ai_confidence,
    } for ticket, category, department in rows]
    primary = tickets[0] if tickets else None
    return {
        "message": "Ticket submission created successfully.",
        "submission_id": str(submission.id),
        "tickets": tickets,
        "ticket_id": primary["ticket_id"] if primary else None,
        "ticket_number": primary["ticket_number"] if primary else None,
        "category": primary["category"] if primary else None,
        "department_id": primary["department_id"] if primary else None,
        "status": primary["status"] if primary else None,
        "human_review_required": submission.analysis.get("human_review_required", False),
        "analysis": submission.analysis,
    }


# --------------------------------------------------
# 2. GET ALL TICKETS FOR THE AUTHENTICATED STUDENT
# --------------------------------------------------

@router.get("/my")
def get_my_tickets(
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    if offset < 0 or not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination values.")
    return _format_student_ticket_list(current_user, db, offset, limit)


@router.get("/student/{student_id}")
def get_student_tickets(
    student_id: UUID,
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(require_roles("STUDENT", "ADMIN")),
    db: Session = Depends(get_db),
):
    if current_user.role == "STUDENT" and student_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own tickets."
        )

    student = db.query(User).filter(
        User.id == student_id,
        User.role == "STUDENT",
        User.is_active.is_(True)
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found."
        )

    if offset < 0 or not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination values.")
    return _format_student_ticket_list(student, db, offset, limit)


# --------------------------------------------------
# 3. GET TICKET DETAILS AND HISTORY
# --------------------------------------------------

@router.get("/{ticket_id}")
def get_ticket_details(
    ticket_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    result = (
        db.query(Ticket, ConcernCategory, Department)
        .join(
            ConcernCategory,
            Ticket.category_id == ConcernCategory.id
        )
        .outerjoin(
            Department,
            Ticket.department_id == Department.id
        )
        .filter(Ticket.id == ticket_id)
        .first()
    )

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    ticket, category, department = result

    if current_user.role == "STUDENT":
        if ticket.student_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this ticket."
            )
    elif current_user.role == "STAFF":
        staff_profile = get_staff_profile_for_user(current_user, db)
        if ticket.department_id != staff_profile.department_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to tickets outside your department."
            )
    elif current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient role permissions."
        )

    history_records = (
        db.query(TicketHistory, User.role)
        .outerjoin(User, TicketHistory.actor_user_id == User.id)
        .filter(TicketHistory.ticket_id == ticket_id)
        .order_by(TicketHistory.created_at.asc())
        .all()
    )

    history = []
    public_statuses = {"SUBMITTED", "IN_PROGRESS", "WAITING_FOR_STUDENT", "RESOLVED", "REJECTED"}
    for record, actor_role in history_records:
        public_student_event = record.is_internal is False and actor_role == "STUDENT"
        safe_status_event = (
            record.is_internal is True
            and record.previous_state in public_statuses
            and record.new_state in public_statuses
        )
        if current_user.role == "STUDENT" and not (public_student_event or safe_status_event):
            continue
        history.append({
            "previous_state": record.previous_state,
            "new_state": record.new_state,
            "note": record.note if current_user.role != "STUDENT" or public_student_event else None,
            "created_at": record.created_at.isoformat() if record.created_at else None,
        })

    submission = db.query(TicketSubmission).filter(TicketSubmission.id == ticket.submission_id).first() if ticket.submission_id else None
    linked_tickets = []
    if submission is not None:
        linked_tickets = [{"ticket_id": str(row.id), "ticket_number": row.ticket_number, "status": row.status} for row in db.query(Ticket).filter(Ticket.submission_id == submission.id).order_by(Ticket.created_at.asc()).all()]

    attachments = db.query(Attachment).filter(Attachment.ticket_id == ticket.id).order_by(Attachment.created_at.asc()).all()

    return {
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "description": ticket.description,
        "attachments": [{"attachment_id": attachment.id, "file_name": attachment.file_name, "file_type": attachment.file_type, "file_size": attachment.file_size, "created_at": attachment.created_at.isoformat() if attachment.created_at else None} for attachment in attachments],
        "original_concern": submission.original_concern if submission else ticket.description,
        "clarification_answer": submission.clarification_answer if submission else None,
        "linked_tickets": linked_tickets,
        "category": category.code,
        "category_label": category.label,
        "department": department.name if department else None,
        "priority": ticket.priority,
        "status": ticket.status,
        "ai_confidence": ticket.ai_confidence,
        "created_at": (
            ticket.created_at.isoformat()
            if ticket.created_at else None
        ),
        "history": history
    }


@router.post("/{ticket_id}/feedback", status_code=status.HTTP_201_CREATED)
def submit_ticket_feedback(
    ticket_id: UUID,
    payload: FeedbackCreateRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    ticket = _get_student_owned_ticket(ticket_id, current_user.id, db)
    if ticket.status != "RESOLVED":
        raise HTTPException(status_code=409, detail="Feedback is available after the ticket is resolved.")
    existing = db.query(Feedback).filter(Feedback.ticket_id == ticket.id).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Feedback has already been submitted for this ticket.")
    row = Feedback(ticket_id=ticket.id, rating=payload.rating, feedback_text=payload.feedback_text)
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Feedback has already been submitted for this ticket.") from exc
    return {"id": row.id, "ticket_id": str(row.ticket_id), "rating": row.rating, "feedback_text": row.feedback_text, "submitted_at": row.submitted_at.isoformat() if row.submitted_at else None}


@router.get("/{ticket_id}/feedback")
def get_ticket_feedback(
    ticket_id: UUID,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    ticket = _get_student_owned_ticket(ticket_id, current_user.id, db)
    row = db.query(Feedback).filter(Feedback.ticket_id == ticket.id).first()
    if row is None:
        return {"submitted": False, "feedback": None}
    return {"submitted": True, "feedback": {"id": row.id, "rating": row.rating, "feedback_text": row.feedback_text, "submitted_at": row.submitted_at.isoformat() if row.submitted_at else None}}


@router.get("/{ticket_id}/messages")
def get_student_ticket_messages(
    ticket_id: UUID,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db)
):
    ticket = _get_student_owned_ticket(ticket_id, current_user.id, db)

    # Fetch only public messages. Internal staff notes must NEVER be visible to students.
    messages = (
        db.query(TicketMessage, User)
        .join(User, TicketMessage.sender_id == User.id)
        .filter(
            TicketMessage.ticket_id == ticket.id,
            TicketMessage.is_internal.is_(False)
        )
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
                "sender_name": user.full_name,
                "sender_role": user.role,
                "message": message.message,
                "created_at": (
                    message.created_at.isoformat()
                    if message.created_at else None
                ),
            }
            for message, user in messages
        ]
    }


@router.post("/{ticket_id}/messages")
def send_student_ticket_message(
    ticket_id: UUID,
    payload: StudentMessageRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db)
):
    ticket = _get_student_owned_ticket(ticket_id, current_user.id, db)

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
        is_internal=False
    )

    try:
        db.add(new_message)
        db.commit()
        db.refresh(new_message)
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not send message."
        ) from exc

    return {
        "message": "Message sent successfully.",
        "message_id": new_message.id,
        "ticket_id": str(ticket.id),
        "sender_id": str(current_user.id),
        "message_text": new_message.message,
        "is_internal": new_message.is_internal,
        "created_at": (
            new_message.created_at.isoformat()
            if new_message.created_at else None
        )
    }


# --------------------------------------------------
# 6. UPLOAD TICKET ATTACHMENT
# --------------------------------------------------

@router.post("/{ticket_id}/attachments")
async def upload_ticket_attachment(
    ticket_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db)
):
    ticket = _get_student_owned_ticket(ticket_id, current_user.id, db)

    original_filename = Path(file.filename or "").name
    extension = Path(original_filename).suffix.lower()

    if not original_filename or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file extension."
        )

    file_content = await file.read(MAX_FILE_SIZE + 1)

    if not file_content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size cannot exceed 5 MB."
        )

    valid_signature = False
    if extension == ".pdf":
        valid_signature = file_content.startswith(b"%PDF-")
    elif extension == ".png":
        valid_signature = file_content.startswith(b"\x89PNG\r\n\x1a\n")
    elif extension in {".jpg", ".jpeg"}:
        valid_signature = file_content.startswith(b"\xff\xd8\xff")
    elif extension == ".docx":
        valid_signature = (
            file_content.startswith(b"PK\x03\x04")
            and b"word/" in file_content
        )

    if not valid_signature:
        raise HTTPException(
            status_code=400,
            detail="File content does not match the selected file type."
        )

    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file content type."
        )

    safe_filename = f"{uuid.uuid4().hex}{extension}"
    storage_path = f"{ticket_id}/{safe_filename}"
    uploaded_to_storage = False

    try:
        supabase.storage.from_(STORAGE_BUCKET).upload(
            path=storage_path,
            file=file_content,
            file_options={
                "content-type": content_type,
                "upsert": "false"
            }
        )
        uploaded_to_storage = True

        attachment = Attachment(
            ticket_id=ticket.id,
            uploaded_by=current_user.id,
            storage_path=storage_path,
            file_name=original_filename,
            file_type=content_type,
            file_size=len(file_content)
        )

        db.add(attachment)
        db.commit()
        db.refresh(attachment)

    except StorageConfigurationError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    except Exception as error:
        db.rollback()
        if uploaded_to_storage:
            try:
                supabase.storage.from_(STORAGE_BUCKET).remove([storage_path])
            except Exception:
                pass
        raise HTTPException(
            status_code=500,
            detail="Attachment upload failed. Please try again."
        ) from error
    finally:
        await file.close()

    return {
        "message": "Attachment uploaded successfully.",
        "attachment": {
            "id": attachment.id,
            "ticket_id": str(attachment.ticket_id),
            "file_name": attachment.file_name,
            "file_type": attachment.file_type,
            "file_size": attachment.file_size,
            "created_at": attachment.created_at.isoformat() if attachment.created_at else None
        }
    }


# --------------------------------------------------
# 7. DOWNLOAD TICKET ATTACHMENT (STUDENT)
# --------------------------------------------------

@router.get("/{ticket_id}/attachments/{attachment_id}/download")
def download_student_ticket_attachment(
    ticket_id: UUID,
    attachment_id: int,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db)
):
    ticket = _get_student_owned_ticket(ticket_id, current_user.id, db)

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
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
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
