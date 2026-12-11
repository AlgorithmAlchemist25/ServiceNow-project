"""Confidence evaluation and model-output sanity checks for UniGuide."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence, Tuple

import numpy as np

try:
    from .triage_config import CANONICAL_MODEL_TO_API_CATEGORY, TriageConfig, to_api_category
except ImportError:
    from triage_config import CANONICAL_MODEL_TO_API_CATEGORY, TriageConfig, to_api_category


@dataclass(frozen=True)
class ConfidenceAssessment:
    """Structured result of validating and scoring a classifier probability vector."""

    is_valid_output: bool
    is_sufficient: bool
    confidence_band: str
    top_category: str
    top_confidence: float
    second_category: str
    second_confidence: float
    margin: float
    ranked_predictions: List[Tuple[str, float]]
    reason: str


def validate_model_probabilities(
    probs: Sequence[float] | np.ndarray,
    classes: Sequence[str] | np.ndarray,
) -> Tuple[bool, str, List[Tuple[str, float]]]:
    """Validate that classifier output is finite, normalized, and maps to known categories."""
    if probs is None or classes is None:
        return False, "Model returned None for probabilities or classes.", []

    arr = np.asarray(probs, dtype=float)
    cls_list = [str(c) for c in classes]

    if arr.ndim != 1 or len(arr) == 0 or len(arr) != len(cls_list):
        return False, "Probability vector shape does not match class labels.", []

    if not np.all(np.isfinite(arr)):
        return False, "Model probabilities contain NaN or infinite values.", []

    if np.any(arr < 0.0) or np.any(arr > 1.0):
        return False, "Model probabilities fall outside [0, 1].", []

    prob_sum = float(arr.sum())
    if not (0.98 <= prob_sum <= 1.02):
        return False, f"Model probability sum ({prob_sum:.4f}) is not normalized.", []

    unknown_classes = [c for c in cls_list if c.strip().upper() not in CANONICAL_MODEL_TO_API_CATEGORY]
    if unknown_classes:
        return False, f"Model returned unrecognized category labels: {unknown_classes}", []

    ranked = sorted(
        [(to_api_category(c), float(p)) for c, p in zip(cls_list, arr)],
        key=lambda item: item[1],
        reverse=True,
    )
    return True, "", ranked


def evaluate_confidence(
    probs: Sequence[float] | np.ndarray,
    classes: Sequence[str] | np.ndarray,
    content_token_count: int,
    config: TriageConfig,
    min_conf_override: float | None = None,
    min_margin_override: float | None = None,
) -> ConfidenceAssessment:
    """Assess whether raw model probabilities meet conservative routing thresholds."""
    is_valid, err_msg, ranked = validate_model_probabilities(probs, classes)
    if not is_valid:
        return ConfidenceAssessment(
            is_valid_output=False,
            is_sufficient=False,
            confidence_band="INVALID",
            top_category="UNKNOWN",
            top_confidence=0.0,
            second_category="UNKNOWN",
            second_confidence=0.0,
            margin=0.0,
            ranked_predictions=[],
            reason=err_msg,
        )

    top_cat, top_p = ranked[0]
    second_cat, second_p = ranked[1] if len(ranked) > 1 else ("UNKNOWN", 0.0)
    margin = float(top_p - second_p)

    min_conf = min_conf_override if min_conf_override is not None else config.min_confidence
    min_margin = min_margin_override if min_margin_override is not None else config.min_margin

    if top_p >= config.high_confidence and margin >= min_margin:
        band = "HIGH"
    elif top_p >= min_conf and margin >= min_margin:
        band = "MODERATE"
    else:
        band = "LOW"

    if content_token_count < config.min_content_tokens:
        return ConfidenceAssessment(
            is_valid_output=True,
            is_sufficient=False,
            confidence_band="LOW",
            top_category=top_cat,
            top_confidence=round(top_p, 4),
            second_category=second_cat,
            second_confidence=round(second_p, 4),
            margin=round(margin, 4),
            ranked_predictions=[(c, round(p, 4)) for c, p in ranked],
            reason="Input contains insufficient domain vocabulary matched by the baseline vectorizer.",
        )

    if top_p < min_conf:
        return ConfidenceAssessment(
            is_valid_output=True,
            is_sufficient=False,
            confidence_band="LOW",
            top_category=top_cat,
            top_confidence=round(top_p, 4),
            second_category=second_cat,
            second_confidence=round(second_p, 4),
            margin=round(margin, 4),
            ranked_predictions=[(c, round(p, 4)) for c, p in ranked],
            reason=(
                f"Top probability ({top_p:.4f}) is below configured minimum confidence ({min_conf:.2f})."
            ),
        )

    if margin < min_margin:
        return ConfidenceAssessment(
            is_valid_output=True,
            is_sufficient=False,
            confidence_band="LOW",
            top_category=top_cat,
            top_confidence=round(top_p, 4),
            second_category=second_cat,
            second_confidence=round(second_p, 4),
            margin=round(margin, 4),
            ranked_predictions=[(c, round(p, 4)) for c, p in ranked],
            reason=(
                f"Top-two probability margin ({margin:.4f}) between {top_cat} and {second_cat} "
                f"is below configured margin ({min_margin:.2f})."
            ),
        )

    return ConfidenceAssessment(
        is_valid_output=True,
        is_sufficient=True,
        confidence_band=band,
        top_category=top_cat,
        top_confidence=round(top_p, 4),
        second_category=second_cat,
        second_confidence=round(second_p, 4),
        margin=round(margin, 4),
        ranked_predictions=[(c, round(p, 4)) for c, p in ranked],
        reason=(
            f"Prediction {top_cat} passed confidence ({top_p:.4f} >= {min_conf:.2f}) "
            f"and margin ({margin:.4f} >= {min_margin:.2f}) checks."
        ),
    )
