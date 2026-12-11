"""Main orchestration for the UniGuide Intelligent AI Triage Engine.

Reuses the existing TF-IDF vectorizer, Logistic Regression baseline model,
PII-safe text cleaning, and configured university department mappings.
Does NOT train a model or automatically create support tickets.
"""

from __future__ import annotations

import argparse
import json
from typing import Any, Dict, List, Optional, Tuple

import joblib

try:
    from .clarification import build_clarification_question, build_concern_explanation
    from .clean_data import clean_text
    from .concern_detector import (
        detect_multi_concern,
        detect_out_of_scope,
        extract_content_tokens,
    )
    from .confidence import evaluate_confidence
    from .response_schema import ConcernRecommendation, TriageResponse
    from .triage_config import (
        HUMAN_REVIEW_ALWAYS_CATEGORIES,
        TriageConfig,
        load_department_catalog,
    )
except ImportError:
    from clarification import build_clarification_question, build_concern_explanation
    from clean_data import clean_text
    from concern_detector import (
        detect_multi_concern,
        detect_out_of_scope,
        extract_content_tokens,
    )
    from confidence import evaluate_confidence
    from response_schema import ConcernRecommendation, TriageResponse
    from triage_config import (
        HUMAN_REVIEW_ALWAYS_CATEGORIES,
        TriageConfig,
        load_department_catalog,
    )


class UniGuideTriageEngine:
    """Explainable triage engine wrapping UniGuide's baseline NLP classifier."""

    def __init__(
        self,
        config: Optional[TriageConfig] = None,
        vectorizer: Any = None,
        classifier: Any = None,
    ) -> None:
        self.config = config or TriageConfig()
        self.dept_lookup, self.desc_lookup = load_department_catalog(
            self.config.department_mapping_path
        )
        self.vectorizer = (
            vectorizer if vectorizer is not None else joblib.load(self.config.vectorizer_path)
        )
        self.classifier = (
            classifier if classifier is not None else joblib.load(self.config.classifier_path)
        )

    def _predict_raw(self, text: str) -> Tuple[Any, Any, List[str]]:
        """Run fitted TF-IDF + LogisticRegression on cleaned text."""
        X_vec = self.vectorizer.transform([text])
        probs = self.classifier.predict_proba(X_vec)[0]
        classes = getattr(self.classifier, "classes_", [])
        content_tokens = extract_content_tokens(text, self.vectorizer, self.config)
        return probs, classes, content_tokens

    def triage(self, student_message: Any) -> Dict[str, Any]:
        """Analyze a student message and return a schema-validated JSON dict."""
        cleaned, is_valid_text, rej_reason = clean_text(student_message)
        if not is_valid_text:
            resp = TriageResponse(
                status="NEEDS_CLARIFICATION",
                concerns=[],
                needs_clarification=True,
                clarification_question=build_clarification_question(""),
                human_confirmation_required=True,
                human_review_required=True,
                message=f"Input could not be processed ({rej_reason}). Please provide more detail.",
            )
            return resp.model_dump()

        # Full-text prediction & content-token inspection
        probs, classes, content_tokens = self._predict_raw(cleaned)
        full_assessment = evaluate_confidence(
            probs=probs,
            classes=classes,
            content_token_count=len(content_tokens),
            config=self.config,
        )

        # Guard against corrupted or invalid model outputs
        if not full_assessment.is_valid_output:
            resp = TriageResponse(
                status="NEEDS_CLARIFICATION",
                concerns=[],
                needs_clarification=True,
                clarification_question=build_clarification_question(cleaned),
                human_confirmation_required=True,
                human_review_required=True,
                message=f"Model output validation failed ({full_assessment.reason}). Routed safely for human review.",
            )
            return resp.model_dump()

        # Check out-of-scope rules (when full prediction isn't strongly in-domain or matches explicit OOS)
        oos = detect_out_of_scope(cleaned, content_tokens)
        if oos.is_out_of_scope and not (
            full_assessment.is_sufficient and full_assessment.confidence_band == "HIGH"
        ):
            resp = TriageResponse(
                status="OUT_OF_SCOPE",
                concerns=[],
                needs_clarification=False,
                clarification_question=None,
                human_confirmation_required=True,
                human_review_required=False,
                message=(
                    f"{oos.reason} No university support department has been assigned. "
                    "If this is a university support issue, please rephrase with the specific department or service needed."
                ),
            )
            return resp.model_dump()

        # Check multi-concern decomposition
        multi_decision, clause_preds, multi_note = detect_multi_concern(
            cleaned_text=cleaned,
            predict_fn=self._predict_raw,
            config=self.config,
        )
        if multi_decision == "AMBIGUOUS_MULTI":
            resp = TriageResponse(
                status="NEEDS_CLARIFICATION",
                concerns=[],
                needs_clarification=True,
                clarification_question=build_clarification_question(
                    cleaned, ambiguous_multi=True
                ),
                human_confirmation_required=True,
                human_review_required=True,
                message=multi_note,
            )
            return resp.model_dump()

        if multi_decision == "MULTI_CONCERN" and len(clause_preds) >= 2:
            concern_items: List[ConcernRecommendation] = []
            for cp in clause_preds:
                cat = cp.assessment.top_category
                dept = self.dept_lookup.get(cat, "UNKNOWN")
                concern_items.append(
                    ConcernRecommendation(
                        category=cat,  # type: ignore[arg-type]
                        department=dept,
                        confidence=cp.assessment.top_confidence,
                        explanation=build_concern_explanation(
                            cat, dept, cp.clause_text, cp.assessment
                        ),
                    )
                )
            resp = TriageResponse(
                status="MULTI_CONCERN",
                concerns=concern_items,
                needs_clarification=False,
                clarification_question=None,
                human_confirmation_required=True,
                human_review_required=True,
                message=(
                    "Multiple concerns were detected. Please review and confirm each recommended "
                    "department before creating separate support requests."
                ),
            )
            return resp.model_dump()

        # Single-concern confidence gate
        if not full_assessment.is_sufficient:
            resp = TriageResponse(
                status="NEEDS_CLARIFICATION",
                concerns=[],
                needs_clarification=True,
                clarification_question=build_clarification_question(
                    cleaned,
                    assessment=full_assessment,
                    dept_lookup=self.dept_lookup,
                ),
                human_confirmation_required=True,
                human_review_required=True,
                message=(
                    f"Prediction confidence is insufficient for safe routing ({full_assessment.reason}). "
                    "Please clarify your concern before creating a support request."
                ),
            )
            return resp.model_dump()

        # Confident single concern
        cat = full_assessment.top_category
        dept = self.dept_lookup.get(cat, "UNKNOWN")
        is_wellbeing = cat in HUMAN_REVIEW_ALWAYS_CATEGORIES
        is_borderline = full_assessment.top_confidence < self.config.borderline_review_threshold
        human_review = is_wellbeing or is_borderline

        if is_wellbeing:
            msg = (
                f"Wellbeing support request routed to {dept}. A human counsellor will assist you; "
                "please confirm before submitting your request."
            )
        elif is_borderline:
            msg = (
                f"Recommended {dept} with moderate confidence ({full_assessment.top_confidence:.2f}). "
                "Please review and confirm the recommended department."
            )
        else:
            msg = f"Please review and confirm the recommended department ({dept})."

        resp = TriageResponse(
            status="SINGLE_CONCERN",
            concerns=[
                ConcernRecommendation(
                    category=cat,  # type: ignore[arg-type]
                    department=dept,
                    confidence=full_assessment.top_confidence,
                    explanation=build_concern_explanation(
                        cat, dept, cleaned, full_assessment
                    ),
                )
            ],
            needs_clarification=False,
            clarification_question=None,
            human_confirmation_required=True,
            human_review_required=human_review,
            message=msg,
        )
        return resp.model_dump()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run UniGuide Intelligent AI Triage Engine.")
    parser.add_argument("--text", type=str, required=True, help="Student complaint message.")
    args = parser.parse_args()

    engine = UniGuideTriageEngine()
    result = engine.triage(args.text)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
