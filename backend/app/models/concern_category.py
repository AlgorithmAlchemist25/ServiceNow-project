from sqlalchemy import Column, Integer, String, Text, Boolean

from app.database import Base


class ConcernCategory(Base):
    __tablename__ = "concern_categories"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, nullable=False, index=True)
    label = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)