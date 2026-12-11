"""Reusable AI service wrapper for integrating UniGuide into a FastAPI backend.

Usage from a backend (with ai-engine/ on PYTHONPATH or sys.path):
    from src.ai_service import UniGuideAIService

    ai_service = UniGuideAIService()
    result = ai_service.analyze_concern("My scholarship has not been credited.")
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

try:
    from .clarification import build_clarification_question
    from .response_schema import TriageResponse
    from .triage_config import TriageConfig
    from .triage_engine import UniGuideTriageEngine
except ImportError:
    from clarification import build_clarification_question
    from response_schema import TriageResponse
    from triage_config import TriageConfig
    from triage_engine import UniGuideTriageEngine


class AIServiceInitializationError(RuntimeError):
    """Raised when the AI engine cannot load its required artifacts or mappings."""


def serialize_response(response: Any) -> Dict[str, Any]:
    """Serialize a TriageResponse (Pydantic v2 or v1) or dict into a JSON-safe dict."""
    if isinstance(response, dict):
        return response
    if hasattr(response, "model_dump"):
        return response.model_dump()
    if hasattr(response, "dict"):
        return response.dict()
    raise TypeError(f"Unsupported response type for serialization: {type(response).__name__}")


class UniGuideAIService:
    """Thread-safe reusable service wrapping a single UniGuideTriageEngine instance."""

    def __init__(
        self,
        config: Optional[TriageConfig] = None,
        engine: Optional[UniGuideTriageEngine] = None,
    ) -> None:
        self.config = config or TriageConfig()
        try:
            self.engine = (
                engine if engine is not None else UniGuideTriageEngine(config=self.config)
            )
        except Exception as exc:
            raise AIServiceInitializationError(
                f"Failed to initialize UniGuideTriageEngine "
                f"(vectorizer={self.config.vectorizer_path}, "
                f"classifier={self.config.classifier_path}, "
                f"mapping={self.config.department_mapping_path}): {exc}"
            ) from exc

    def _build_invalid_input_response(self, reason: str) -> Dict[str, Any]:
        """Return a schema-validated NEEDS_CLARIFICATION response for invalid inputs."""
        resp = TriageResponse(
            status="NEEDS_CLARIFICATION",
            concerns=[],
            needs_clarification=True,
            clarification_question=build_clarification_question(""),
            human_confirmation_required=True,
            human_review_required=True,
            message=f"Invalid input ({reason}). Please submit a valid text concern.",
        )
        return serialize_response(resp)

    def _prepare_combined_text(
        self,
        concern: Any,
        clarification_answer: Any = None,
    ) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """Validate input types and combine original concern with clarification answer."""
        if not isinstance(concern, str):
            return None, self._build_invalid_input_response(
                f"concern must be a string, got {type(concern).__name__}"
            )

        if clarification_answer is not None and not isinstance(clarification_answer, str):
            return None, self._build_invalid_input_response(
                f"clarification_answer must be a string or None, got {type(clarification_answer).__name__}"
            )

        orig = concern.strip()
        if clarification_answer is not None:
            clar = clarification_answer.strip()
            if clar:
                combined = f"{orig} {clar}".strip() if orig else clar
                return combined, None

        return concern, None

    def analyze_concern(
        self,
        concern: Any,
        clarification_answer: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Analyze a student concern (optionally enriched with a clarification answer).

        Returns a JSON-serializable, Pydantic-validated dictionary.
        """
        prepared, invalid_resp = self._prepare_combined_text(concern, clarification_answer)
        if invalid_resp is not None:
            return invalid_resp

        raw_result = self.engine.triage(prepared)
        validated = TriageResponse.model_validate(raw_result)
        return serialize_response(validated)

    def analyze_concern_model(
        self,
        concern: Any,
        clarification_answer: Optional[str] = None,
    ) -> TriageResponse:
        """Analyze a student concern and return the validated Pydantic TriageResponse."""
        result_dict = self.analyze_concern(
            concern=concern,
            clarification_answer=clarification_answer,
        )
        return TriageResponse.model_validate(result_dict)
