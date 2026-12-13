from pydantic import BaseModel, ConfigDict, Field, field_validator


class ConcernRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concern: str = Field(min_length=3, max_length=5000, description="The student's concern")
    clarification_answer: str | None = Field(default=None, max_length=2000)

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
