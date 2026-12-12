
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
    Form
)

from sqlalchemy.orm import Session

from pydantic import BaseModel, Field

from app.database import get_db
from app.models import (
    User,
    Department,
    ConcernCategory,
    RoutingRule,
    Attachment,
    Ticket,
    TicketHistory,
    TicketMessage
)
from app.schemas.ticket import TicketCreateRequest
from app.services.ai_service import ai_service
from app.services.supabase_storage import supabase, STORAGE_BUCKET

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


# --------------------------------------------------
# 1. CREATE A TICKET
# --------------------------------------------------

@router.post("/")
def create_ticket(
    payload: TicketCreateRequest,
    db: Session = Depends(get_db)
):
    # 1. Require explicit student confirmation.
    if not payload.confirmed:
        raise HTTPException(
            status_code=400,
            detail="Student confirmation is required."
        )

    # 2. Verify that the student exists and is active.
    student = db.query(User).filter(
        User.id == payload.student_id,
        User.is_active == True,
        User.role == "STUDENT"
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Active student not found."
        )

    # 3. Re-analyze the concern using the existing AI engine.
    result = ai_service.analyze_concern(payload.concern)

    if result.get("needs_clarification"):
        raise HTTPException(
            status_code=400,
            detail={
                "message": "The concern needs clarification before ticket creation.",
                "clarification_question": result.get(
                    "clarification_question"
                )
            }
        )

    if result.get("status") != "SINGLE_CONCERN":
        raise HTTPException(
            status_code=400,
            detail="This endpoint currently supports single-concern tickets only."
        )

    concerns = result.get("concerns", [])

    if not concerns:
        raise HTTPException(
            status_code=400,
            detail="The AI could not identify a valid concern."
        )

    # 4. Verify that the student confirmed the AI-predicted category.
    predicted_category = concerns[0].get("category")

    if predicted_category != payload.confirmed_category:
        raise HTTPException(
            status_code=400,
            detail="The confirmed category does not match the latest AI recommendation. Analyze the concern again."
        )

    # 5. Find the category in the database.
    category = db.query(ConcernCategory).filter(
        ConcernCategory.code == predicted_category,
        ConcernCategory.is_active == True
    ).first()

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Concern category not found or inactive."
        )

    # 6. Find the active routing rule.
    routing_rule = db.query(RoutingRule).filter(
        RoutingRule.category_id == category.id,
        RoutingRule.is_active == True
    ).first()

    if not routing_rule:
        raise HTTPException(
            status_code=404,
            detail="No active routing rule exists for this category."
        )

    department_id = routing_rule.department_id

    # 7. Generate a unique ticket number.
    ticket_number = (
        f"UG-{datetime.now(timezone.utc):%Y%m%d}-"
        f"{uuid4().hex[:8].upper()}"
    )

    # 8. Create the ticket.
    ticket = Ticket(
        ticket_number=ticket_number,
        student_id=student.id,
        category_id=category.id,
        department_id=department_id,
        description=payload.concern,
        priority="NORMAL",
        status="SUBMITTED",
        ai_confidence=concerns[0].get("confidence"),
    )

    db.add(ticket)
    db.flush()

    # 9. Record the initial ticket history.
    history = TicketHistory(
        ticket_id=ticket.id,
        actor_user_id=student.id,
        previous_state=None,
        new_state="SUBMITTED",
        note="Ticket created after student confirmation."
    )

    db.add(history)
    db.commit()
    db.refresh(ticket)

    return {
        "message": "Ticket created successfully.",
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "category": category.code,
        "department_id": department_id,
        "status": ticket.status,
        "human_review_required": result.get(
            "human_review_required", False
        )
    }


# --------------------------------------------------
# 2. GET ALL TICKETS FOR A STUDENT
# --------------------------------------------------

@router.get("/student/{student_id}")
def get_student_tickets(
    student_id: UUID,
    db: Session = Depends(get_db)
):
    # 1. Verify that the student exists.
    student = db.query(User).filter(
        User.id == student_id,
        User.role == "STUDENT",
        User.is_active == True
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found."
        )

    # 2. Fetch all tickets belonging to this student.
    results = (
        db.query(Ticket, ConcernCategory, Department)
        .join(
            ConcernCategory,
            Ticket.category_id == ConcernCategory.id
        )
        .outerjoin(
            Department,
            Ticket.department_id == Department.id
        )
        .filter(Ticket.student_id == student_id)
        .order_by(Ticket.created_at.desc())
        .all()
    )

    # 3. Format the response.
    tickets = []

    for ticket, category, department in results:
        tickets.append({
            "ticket_id": str(ticket.id),
            "ticket_number": ticket.ticket_number,
            "description": ticket.description,
            "category": category.code,
            "category_label": category.label,
            "department": department.name if department else None,
            "priority": ticket.priority,
            "status": ticket.status,
            "ai_confidence": ticket.ai_confidence,
            "created_at": (
                ticket.created_at.isoformat()
                if ticket.created_at else None
            )
        })

    return {
        "student_id": str(student.id),
        "student_name": student.full_name,
        "total_tickets": len(tickets),
        "tickets": tickets
    }


# --------------------------------------------------
# 3. GET TICKET DETAILS AND HISTORY
# --------------------------------------------------

@router.get("/{ticket_id}")
def get_ticket_details(
    ticket_id: UUID,
    db: Session = Depends(get_db)
):
    # 1. Find the ticket.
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

    # 2. Fetch ticket history.
    history_records = (
        db.query(TicketHistory)
        .filter(TicketHistory.ticket_id == ticket_id)
        .order_by(TicketHistory.created_at.asc())
        .all()
    )

    # 3. Format history using the TicketHistory model fields.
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

    # 4. Return ticket details.
    return {
        "ticket_id": str(ticket.id),
        "ticket_number": ticket.ticket_number,
        "description": ticket.description,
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

@router.get("/{ticket_id}/messages")
def get_student_ticket_messages(
    ticket_id: str,
    student_id: str,
    db: Session = Depends(get_db)
):
    # Check whether the ticket exists and belongs to this student
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id,
        Ticket.student_id == student_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found or you do not have access to it."
        )

    # Fetch only public messages.
    # Internal staff notes must NEVER be visible to students.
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
                "created_at": message.created_at,
            }
            for message, user in messages
        ]
    }

@router.post("/{ticket_id}/messages")
def send_student_ticket_message(
    ticket_id: str,
    student_id: str,
    payload: StudentMessageRequest,
    db: Session = Depends(get_db)
):
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id,
        Ticket.student_id == student_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found or you do not have access to it."
        )

    message_text = payload.message.strip()

    if not message_text:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    new_message = TicketMessage(
        ticket_id=ticket.id,
        sender_id=ticket.student_id,
        message=message_text,
        is_internal=False
    )

    try:
        db.add(new_message)
        db.commit()
        db.refresh(new_message)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not send message."
        )

    return {
        "message": "Message sent successfully.",
        "message_id": new_message.id,
        "ticket_id": str(ticket.id),
        "sender_id": str(ticket.student_id),
        "message_text": new_message.message,
        "is_internal": new_message.is_internal,
        "created_at": new_message.created_at
    }

# --------------------------------------------------
# 6. UPLOAD TICKET ATTACHMENT
# --------------------------------------------------

@router.post("/{ticket_id}/attachments")
async def upload_ticket_attachment(
    ticket_id: UUID,
    student_id: UUID = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    # 1. Verify that the ticket belongs to this student.
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id,
        Ticket.student_id == student_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found or you do not have access to it."
        )

    # 2. Validate the filename and extension.
    original_filename = Path(file.filename or "").name
    extension = Path(original_filename).suffix.lower()

    if not original_filename or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file extension."
        )

    # 3. Read the file with a strict size limit.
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

    # 4. Verify the actual file signature.
    valid_signature = False

    if extension == ".pdf":
        valid_signature = file_content.startswith(b"%PDF-")

    elif extension == ".png":
        valid_signature = file_content.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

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

    # 5. Verify the browser-provided content type.
    content_type = (file.content_type or "").lower()

    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file content type."
        )

    # 6. Generate a unique private storage path.
    safe_filename = f"{uuid.uuid4().hex}{extension}"
    storage_path = f"{ticket_id}/{safe_filename}"

    uploaded_to_storage = False

    try:
        # 7. Upload the file to private Supabase Storage.
        supabase.storage.from_(STORAGE_BUCKET).upload(
            path=storage_path,
            file=file_content,
            file_options={
                "content-type": content_type,
                "upsert": "false"
            }
        )

        uploaded_to_storage = True

        # 8. Save attachment metadata in PostgreSQL.
        attachment = Attachment(
            ticket_id=ticket.id,
            uploaded_by=student_id,
            storage_path=storage_path,
            file_name=original_filename,
            file_type=content_type,
            file_size=len(file_content)
        )

        db.add(attachment)
        db.commit()
        db.refresh(attachment)

    except Exception as error:
        db.rollback()

        # If the database operation fails, remove the uploaded file.
        if uploaded_to_storage:
            try:
                supabase.storage.from_(STORAGE_BUCKET).remove(
                    [storage_path]
                )
            except Exception:
                pass

        raise HTTPException(
            status_code=500,
            detail="Attachment upload failed. Please try again."
        ) from error

    finally:
        await file.close()

    # 9. Return metadata only. Never expose the private storage path.
    return {
        "message": "Attachment uploaded successfully.",
        "attachment": {
            "id": attachment.id,
            "ticket_id": str(attachment.ticket_id),
            "file_name": attachment.file_name,
            "file_type": attachment.file_type,
            "file_size": attachment.file_size,
            "created_at": attachment.created_at.isoformat()
        }
    }

# --------------------------------------------------
# 7. DOWNLOAD TICKET ATTACHMENT (STUDENT)
# --------------------------------------------------

@router.get("/{ticket_id}/attachments/{attachment_id}/download")
def download_student_ticket_attachment(
    ticket_id: UUID,
    attachment_id: int,
    student_id: UUID,
    db: Session = Depends(get_db)
):
    # 1. Verify ticket ownership.
    ticket = db.query(Ticket).filter(
        Ticket.id == ticket_id,
        Ticket.student_id == student_id
    ).first()

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found or you do not have access to it."
        )

    # 2. Find attachment belonging to this ticket.
    attachment = db.query(Attachment).filter(
        Attachment.id == attachment_id,
        Attachment.ticket_id == ticket.id
    ).first()

    if not attachment:
        raise HTTPException(
            status_code=404,
            detail="Attachment not found."
        )

    # 3. Generate temporary signed URL.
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