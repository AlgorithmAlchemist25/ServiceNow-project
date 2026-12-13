import uuid

from sqlalchemy import (
    Column, String, Text, Integer, ForeignKey,
    DateTime, Float, func
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Human-readable ticket reference
    ticket_number = Column(
        String,
        unique=True,
        nullable=False,
        index=True
    )

    student_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )

    category_id = Column(
        Integer,
        ForeignKey("concern_categories.id"),
        nullable=False
    )

    description = Column(Text, nullable=False)

    department_id = Column(
        Integer,
        ForeignKey("departments.id"),
        nullable=True
    )

    assigned_staff_id = Column(
        Integer,
        ForeignKey("staff_profiles.id"),
        nullable=True
    )

    # Optional link between tickets created from one multi-concern submission.
    parent_ticket_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tickets.id"),
        nullable=True
    )

    submission_id = Column(
        UUID(as_uuid=True),
        ForeignKey("ticket_submissions.id"),
        nullable=True,
        index=True,
    )

    priority = Column(String, default="NORMAL", nullable=False)
    status = Column(String, default="SUBMITTED", nullable=False)

    ai_confidence = Column(Float, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )