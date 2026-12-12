
from typing import Optional

from pydantic import BaseModel, Field


class ConcernRequest(BaseModel):
    concern: str = Field(
        ...,
        min_length=3,
        max_length=5000,
        description="The student's concern"
    )

    clarification_answer: Optional[str] = None
