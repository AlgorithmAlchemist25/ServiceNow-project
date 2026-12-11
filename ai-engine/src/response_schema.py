"""Pydantic schema validation for structured UniGuide Triage Engine responses."""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

try:
    from .triage_config import HANDLING_STATES
except ImportError:
    from triage_config import HANDLING_STATES

TriageStatus = Literal[
    "SINGLE_CONCERN",
    "MULTI_CONCERN",
    "NEEDS_CLARIFICATION",
    "OUT_OF_SCOPE",
    "UNKNOWN",
]

ValidConcernCategory = Literal[
    "ACADEMIC_ADVISING",
    "LEARNING_SUPPORT",
    "FINANCIAL_AID",
    "ACCOUNTS",
    "EXAMINATION",
    "ADMINISTRATION",
    "HOSTEL_SUPPORT",
    "TRANSPORT",
    "WELLBEING_SUPPORT",
]


class ConcernRecommendation(BaseModel):
    """Single recommended support category and department."""

    category: ValidConcernCategory
    department: str = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    explanation: str = Field(..., min_length=3)

    @model_validator(mode="after")
    def _ensure_department_not_handling_state(self) -> "ConcernRecommendation":
        if self.category in HANDLING_STATES:
            raise ValueError(f"Concern category cannot be a handling state: {self.category}")
        if self.department.upper() in {"NONE", "MULTIPLE", "UNKNOWN"}:
            raise ValueError(f"Invalid department mapping for concern: {self.department}")
        return self


class TriageResponse(BaseModel):
    """Top-level structured response returned by the UniGuide Triage Engine."""

    status: TriageStatus
    concerns: List[ConcernRecommendation] = Field(default_factory=list)
    needs_clarification: bool
    clarification_question: Optional[str] = None
    human_confirmation_required: bool = True
    human_review_required: bool
    message: str = Field(..., min_length=3)

    @model_validator(mode="after")
    def _validate_status_invariants(self) -> "TriageResponse":
        if self.status == "SINGLE_CONCERN":
            if len(self.concerns) != 1:
                raise ValueError("SINGLE_CONCERN must contain exactly 1 concern.")
            if self.needs_clarification:
                raise ValueError("SINGLE_CONCERN cannot have needs_clarification=True.")
        elif self.status == "MULTI_CONCERN":
            if len(self.concerns) < 2:
                raise ValueError("MULTI_CONCERN must contain at least 2 concerns.")
            if self.needs_clarification:
                raise ValueError("MULTI_CONCERN cannot have needs_clarification=True.")
            if not self.human_review_required:
                raise ValueError("MULTI_CONCERN must require human review.")
        elif self.status in {"NEEDS_CLARIFICATION", "OUT_OF_SCOPE", "UNKNOWN"}:
            if self.concerns:
                raise ValueError(f"{self.status} must not populate recommended concerns.")
        if self.needs_clarification and not self.clarification_question:
            raise ValueError("needs_clarification=True requires a non-empty clarification_question.")
        if not self.human_confirmation_required:
            raise ValueError("UniGuide requires human_confirmation_required=True before ticket creation.")
        return self
