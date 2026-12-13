import uuid

from sqlalchemy import Column, DateTime, ForeignKey, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class TicketSubmission(Base):
    __tablename__ = "ticket_submissions"
    __table_args__ = (
        UniqueConstraint("student_id", "idempotency_key", name="uq_submission_student_key"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    idempotency_key = Column(String(128), nullable=False)
    original_concern = Column(Text, nullable=False)
    clarification_answer = Column(Text, nullable=True)
    analysis = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
