"""Configurable settings, thresholds, and department lookup for the UniGuide Triage Engine.

Thresholds were selected empirically on dataset/processed/validation.csv (n=57)
without touching test.csv or official_source_test.csv:
- On validation.csv, median correct top_prob is 0.2899 (p25=0.2360) and median
  wrong top_prob is 0.2005 (p75=0.2512).
- Median correct (top1 - top2) probability margin is 0.1470 vs 0.0429 for wrong.
- Setting min_confidence=0.28 and min_margin=0.06 accepts 26/57 (45.6%) of
  validation examples at 92.3% precision (24/26 correct, 2 wrong).
- High-confidence threshold 0.45 achieves 100.0% precision on validation.csv (7/7).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, FrozenSet, Tuple

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = AI_ENGINE_ROOT / "models"
MAPPINGS_DIR = AI_ENGINE_ROOT / "dataset" / "mappings"

CANONICAL_MODEL_TO_API_CATEGORY: Dict[str, str] = {
    "ACADEMIC ADVISING": "ACADEMIC_ADVISING",
    "LEARNING SUPPORT": "LEARNING_SUPPORT",
    "FINANCIAL AID": "FINANCIAL_AID",
    "ACCOUNTS": "ACCOUNTS",
    "EXAMINATION": "EXAMINATION",
    "ADMINISTRATION": "ADMINISTRATION",
    "HOSTEL SUPPORT": "HOSTEL_SUPPORT",
    "TRANSPORT": "TRANSPORT",
    "WELLBEING SUPPORT": "WELLBEING_SUPPORT",
}

API_TO_MODEL_CATEGORY: Dict[str, str] = {
    v: k for k, v in CANONICAL_MODEL_TO_API_CATEGORY.items()
}

HANDLING_STATES: FrozenSet[str] = frozenset(
    {"OUT_OF_SCOPE", "UNKNOWN", "NEEDS_CLARIFICATION", "MULTI_CONCERN"}
)

HUMAN_REVIEW_ALWAYS_CATEGORIES: FrozenSet[str] = frozenset({"WELLBEING_SUPPORT"})


@dataclass(frozen=True)
class TriageConfig:
    """Configurable thresholds and artifact paths for UniGuide triage."""

    vectorizer_path: Path = MODELS_DIR / "tfidf_vectorizer.joblib"
    classifier_path: Path = MODELS_DIR / "logistic_regression.joblib"
    department_mapping_path: Path = MAPPINGS_DIR / "department_mapping.json"

    # Empirically grounded on validation.csv (n=57)
    min_confidence: float = 0.28
    min_margin: float = 0.06
    high_confidence: float = 0.45

    # Clause-level thresholds for multi-concern decomposition
    multi_concern_min_confidence: float = 0.26
    multi_concern_min_margin: float = 0.05

    # Minimum non-stopword TF-IDF vocabulary hits required for non-clarification routing
    min_content_tokens: int = 1

    # Borderline moderate predictions (< borderline_review_threshold) trigger human_review_required
    borderline_review_threshold: float = 0.34

    # Generic English/Tanglish filler tokens ignored when checking domain vocabulary match
    non_domain_tokens: FrozenSet[str] = field(
        default_factory=lambda: frozenset(
            {
                "a", "an", "the", "i", "me", "my", "we", "our", "you", "your",
                "is", "am", "are", "was", "were", "be", "been", "to", "of",
                "in", "on", "at", "for", "with", "about", "from", "by", "as",
                "and", "or", "but", "so", "that", "this", "it", "its", "not",
                "no", "have", "has", "had", "do", "does", "did", "can", "could",
                "would", "will", "please", "pls", "sir", "mam", "need", "want",
                "help", "problem", "issue", "issues", "write", "tell", "get",
            }
        )
    )


def load_department_catalog(
    mapping_path: Path | None = None,
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Load configured category -> department and description lookups from JSON.

    Keys are normalized to API underscore format (e.g. 'FINANCIAL_AID') while
    preserving the exact configured department strings from department_mapping.json.
    """
    path = mapping_path or (MAPPINGS_DIR / "department_mapping.json")
    with path.open("r", encoding="utf-8") as f:
        data: Dict[str, Any] = json.load(f)

    dept_lookup: Dict[str, str] = {}
    desc_lookup: Dict[str, str] = {}

    for raw_cat, info in data.get("categories", {}).items():
        api_cat = to_api_category(raw_cat)
        dept_lookup[api_cat] = str(info["department"])
        desc_lookup[api_cat] = str(info.get("description", ""))

    for state, info in data.get("handling_states", {}).items():
        api_state = to_api_category(state)
        dept_lookup[api_state] = str(info["department"])
        desc_lookup[api_state] = str(info.get("description", ""))

    return dept_lookup, desc_lookup


def to_api_category(label: str) -> str:
    """Convert space-separated model/mapping label to canonical API enum format."""
    cleaned = str(label).strip().upper()
    if cleaned in CANONICAL_MODEL_TO_API_CATEGORY:
        return CANONICAL_MODEL_TO_API_CATEGORY[cleaned]
    return cleaned.replace(" ", "_")
