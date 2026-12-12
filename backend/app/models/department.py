from sqlalchemy import Column, String, Boolean, Text, Integer

from app.database import Base


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    contact_details = Column(String, nullable=True)
    office_hours = Column(Text, nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)