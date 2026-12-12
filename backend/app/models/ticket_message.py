
from sqlalchemy import (
    Column, Integer, Text, Boolean,
    ForeignKey, DateTime, func
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class TicketMessage(Base):
    __tablename__ = "ticket_messages"

    id = Column(Integer, primary_key=True, index=True)

    ticket_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tickets.id"),
        nullable=False,
        index=True
    )

    sender_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False
    )

    message = Column(Text, nullable=False)

    # False = visible to the student; True = internal staff note.
    is_internal = Column(Boolean, default=False, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
