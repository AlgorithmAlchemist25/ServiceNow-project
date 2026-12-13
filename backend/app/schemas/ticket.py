from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ConfirmedRoute(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=2, max_length=64)
    department_id: int = Field(gt=0)

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        return value.strip().upper()


class TicketCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concern: str = Field(min_length=3, max_length=5000)
    clarification_answer: str | None = Field(default=None, max_length=2000)
    confirmed_routes: list[ConfirmedRoute] = Field(min_length=1, max_length=9)
    confirmed: bool

    @field_validator("concern")
    @classmethod
    def trim_concern(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Concern must contain at least three non-whitespace characters.")
        return value

    @field_validator("clarification_answer")
    @classmethod
    def trim_clarification(cls, value: str | None) -> str | None:
        value = value.strip() if value is not None else None
        return value or None

    @model_validator(mode="after")
    def unique_confirmed_routes(self):
        categories = [route.category for route in self.confirmed_routes]
        if len(categories) != len(set(categories)):
            raise ValueError("Each confirmed category must appear only once.")
        return self


class FeedbackCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int = Field(ge=1, le=5)
    feedback_text: str | None = Field(default=None, max_length=5000)

    @field_validator("feedback_text")
    @classmethod
    def trim_feedback(cls, value: str | None) -> str | None:
        value = value.strip() if value is not None else None
        return value or None
