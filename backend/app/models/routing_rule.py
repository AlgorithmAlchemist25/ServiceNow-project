from sqlalchemy import (
    Column, Integer, String, Boolean, ForeignKey, JSON
)

from app.database import Base


class RoutingRule(Base):
    __tablename__ = "routing_rules"

    id = Column(Integer, primary_key=True, index=True)

    category_id = Column(
        Integer,
        ForeignKey("concern_categories.id"),
        nullable=False
    )

    department_id = Column(
        Integer,
        ForeignKey("departments.id"),
        nullable=False
    )

    priority_policy = Column(String, default="NORMAL", nullable=False)
    escalation_config = Column(JSON, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)