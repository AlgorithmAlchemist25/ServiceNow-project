"""Multi-concern clause separation and out-of-scope detection for UniGuide."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    from .confidence import ConfidenceAssessment, evaluate_confidence
    from .triage_config import TriageConfig
except ImportError:
    from confidence import ConfidenceAssessment, evaluate_confidence
    from triage_config import TriageConfig

CLAUSE_SPLIT_RE = re.compile(
    r"\s*(?:;|\band\s+also\b|\bas\s+well\s+as\b|\bplus\b|,\s*and\b|\band\b|\balso\b)\s*",
    re.IGNORECASE,
)

CREATIVE_OR_GENERAL_OOS_RE = re.compile(
    r"\b(?:write\s+(?:a|me\s+a)?\s*(?:poem|story|essay|song|code|script)|"
    r"tell\s+(?:me\s+)?a\s+joke|weather\s+(?:today|forecast)|recipe\s+for|"
    r"translate\s+this|order\s+food|capital\s+of\b)",
    re.IGNORECASE,
)

UNSUPPORTED_CAMPUS_OOS_RE = re.compile(
    r"\b(?:wifi|wi-fi|projector|projectors|hdmi|laggy\s+computers?|"
    r"canteen|teacup|cafeteria|gym\s+equipment|prayer\s+room|"
    r"parking\s+(?:lot|space|spaces|basement|area)|"
    r"classroom\s+(?:ac|fan|lights?|window)|elevator|lift)\b",
    re.IGNORECASE,
)

HOSTEL_GUARD_RE = re.compile(r"\b(?:hostel|dorm|dormitory|warden)\b", re.IGNORECASE)

VAGUE_SUPPORT_HINT_RE = re.compile(
    r"\b(?:college|university|campus|portal|account|form|application|status|"
    r"problem|issue|help|konjam|sir|madam|mam|pass|certificate|register|"
    r"registration|fee|fees|exam|scholarship|hostel|bus|attendance|counsellor|"
    r"counselor|study|assignment|subject|adviser|advisor|id\s*card|bonafide|"
    r"hall\s*ticket|revaluation|timetable|stress|emotional)\b",
    re.IGNORECASE,
)

EXPLICIT_AMBIGUOUS_MULTI_RE = re.compile(
    r"\b(?:two\s+(?:things|problems|issues)|multiple\s+(?:problems|issues)|something\s+else)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class OutOfScopeResult:
    is_out_of_scope: bool
    reason: str


@dataclass(frozen=True)
class ClausePrediction:
    clause_text: str
    assessment: ConfidenceAssessment


def extract_content_tokens(
    cleaned_text: str,
    vectorizer: Any,
    config: TriageConfig,
) -> List[str]:
    """Return TF-IDF matched tokens excluding generic non-domain filler words."""
    X = vectorizer.transform([cleaned_text])
    inv_vocab = {idx: tok for tok, idx in vectorizer.vocabulary_.items()}
    matched = [inv_vocab[i] for i in X.indices if i in inv_vocab]
    content = []
    for tok in matched:
        parts = tok.split()
        if any(p not in config.non_domain_tokens for p in parts):
            content.append(tok)
    return content


def detect_out_of_scope(
    cleaned_text: str,
    content_tokens: List[str],
) -> OutOfScopeResult:
    """Detect obvious out-of-scope requests without guessing arbitrary departments."""
    if CREATIVE_OR_GENERAL_OOS_RE.search(cleaned_text):
        return OutOfScopeResult(
            is_out_of_scope=True,
            reason="The message appears to be a general or creative request rather than a university student support concern.",
        )

    if UNSUPPORTED_CAMPUS_OOS_RE.search(cleaned_text) and not HOSTEL_GUARD_RE.search(cleaned_text):
        return OutOfScopeResult(
            is_out_of_scope=True,
            reason="This campus facility or IT/infrastructure topic is outside UniGuide's currently configured nine support departments.",
        )

    if len(content_tokens) == 0 and not VAGUE_SUPPORT_HINT_RE.search(cleaned_text):
        return OutOfScopeResult(
            is_out_of_scope=True,
            reason="The message does not match any university student support domain terms.",
        )

    return OutOfScopeResult(is_out_of_scope=False, reason="")


def split_candidate_clauses(cleaned_text: str) -> List[str]:
    """Split a message into candidate concern clauses on common connectors."""
    raw_parts = [p.strip(" ,.;") for p in CLAUSE_SPLIT_RE.split(cleaned_text)]
    return [p for p in raw_parts if len(p.split()) >= 2]


def detect_multi_concern(
    cleaned_text: str,
    predict_fn: Callable[[str], Tuple[Any, Any, List[str]]],
    config: TriageConfig,
) -> Tuple[str, List[ClausePrediction], str]:
    """Detect whether a message contains two or more distinct UniGuide concerns.

    Returns:
        (decision, clause_predictions, note)
        where decision is one of: 'MULTI_CONCERN', 'AMBIGUOUS_MULTI', 'NOT_MULTI'.
    """
    if EXPLICIT_AMBIGUOUS_MULTI_RE.search(cleaned_text):
        return (
            "AMBIGUOUS_MULTI",
            [],
            "The message references multiple unspecified issues and requires clarification.",
        )

    clauses = split_candidate_clauses(cleaned_text)
    if len(clauses) < 2:
        return "NOT_MULTI", [], ""

    confident_by_category: Dict[str, ClausePrediction] = {}
    ordered_predictions: List[ClausePrediction] = []
    low_conf_clauses = 0

    for clause in clauses:
        probs, classes, content_tokens = predict_fn(clause)
        assessment = evaluate_confidence(
            probs=probs,
            classes=classes,
            content_token_count=len(content_tokens),
            config=config,
            min_conf_override=config.multi_concern_min_confidence,
            min_margin_override=config.multi_concern_min_margin,
        )
        if not assessment.is_valid_output:
            return "NOT_MULTI", [], ""

        if assessment.is_sufficient:
            cp = ClausePrediction(clause_text=clause, assessment=assessment)
            ordered_predictions.append(cp)
            cat = assessment.top_category
            if (
                cat not in confident_by_category
                or assessment.top_confidence > confident_by_category[cat].assessment.top_confidence
            ):
                confident_by_category[cat] = cp
        else:
            low_conf_clauses += 1

    if len(confident_by_category) >= 2:
        unique_ordered: List[ClausePrediction] = []
        seen = set()
        for cp in ordered_predictions:
            cat = cp.assessment.top_category
            if cat not in seen:
                seen.add(cat)
                unique_ordered.append(confident_by_category[cat])
        return (
            "MULTI_CONCERN",
            unique_ordered,
            f"Detected {len(unique_ordered)} distinct support concerns across separate clauses.",
        )

    return "NOT_MULTI", [], ""
