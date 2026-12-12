
from uuid import UUID

from pydantic import BaseModel, Field


class TicketCreateRequest(BaseModel):
    student_id: UUID

    concern: str = Field(
        ...,
        min_length=3,
        max_length=5000
    )

    confirmed_category: str

    confirmed: bool
