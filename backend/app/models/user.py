import uuid

from sqlalchemy import Boolean, Column, String, false
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, nullable=False, index=True)
    full_name = Column(String, nullable=False)
    university_identifier = Column(String, unique=True, nullable=True)

    # STUDENT, STAFF or ADMIN
    role = Column(String, nullable=False, default="STUDENT")

    password_hash = Column(String, nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)

    # Set true only after a trusted university identity check has completed.
    is_identity_verified = Column(
        Boolean, default=False, server_default=false(), nullable=False
    )
