from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Integer, String, Text, func, true,
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class TicketHistory(Base):
    __tablename__ = "ticket_history"

    id = Column(Integer, primary_key=True, index=True)

    ticket_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tickets.id"),
        nullable=False
    )

    actor_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True
    )

    previous_state = Column(String, nullable=True)
    new_state = Column(String, nullable=False)

    note = Column(Text, nullable=True)
    # Internal by default; student-created public notes opt in explicitly.
    is_internal = Column(Boolean, default=True, server_default=true(), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
