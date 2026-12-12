from sqlalchemy import (
    Column, Integer, String, Text,
    ForeignKey, DateTime, func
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

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )