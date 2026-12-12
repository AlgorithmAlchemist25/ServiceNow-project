from sqlalchemy import Column, Integer, String, ForeignKey, JSON, Boolean
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class StaffProfile(Base):
    __tablename__ = "staff_profiles"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    department_id = Column(
        Integer,
        ForeignKey("departments.id"),
        nullable=False
    )

    permissions = Column(JSON, nullable=True)
    is_available = Column(Boolean, default=True, nullable=False)