
from sqlalchemy import (
    Column, Integer, Text,
    ForeignKey, DateTime, func,
    CheckConstraint
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)

    ticket_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tickets.id"),
        nullable=False,
        unique=True
    )

    rating = Column(Integer, nullable=True)
    feedback_text = Column(Text, nullable=True)

    submitted_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "rating IS NULL OR (rating >= 1 AND rating <= 5)",
            name="check_feedback_rating"
        ),
    )
