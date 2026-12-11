"""Simple baseline prediction script for UniGuide student complaints.

Loads the fitted TF-IDF vectorizer and Logistic Regression classifier and
returns predicted category, recommended department, confidence score, and
top alternative categories. Never creates tickets automatically.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import joblib

from clean_data import clean_text

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = AI_ENGINE_ROOT / "models"
MAPPINGS_DIR = AI_ENGINE_ROOT / "dataset" / "mappings"


def load_artifacts() -> tuple[Any, Any, Dict[str, str]]:
    """Load saved TF-IDF vectorizer, Logistic Regression classifier, and department lookup."""
    vec_path = MODELS_DIR / "tfidf_vectorizer.joblib"
    clf_path = MODELS_DIR / "logistic_regression.joblib"
    if not vec_path.exists() or not clf_path.exists():
        raise FileNotFoundError(
            "Baseline model artifacts not found. Run 'python src/train_baseline.py' first."
        )
    vectorizer = joblib.load(vec_path)
    classifier = joblib.load(clf_path)

    with (MAPPINGS_DIR / "department_mapping.json").open("r", encoding="utf-8") as f:
        dept_data = json.load(f)
    dept_lookup = {
        cat: info["department"] for cat, info in dept_data["categories"].items()
    }
    return vectorizer, classifier, dept_lookup


def predict_concern(text: str, top_k_alternatives: int = 3) -> Dict[str, Any]:
    """Predict UniGuide category, recommended department, confidence, and top alternatives."""
    cleaned, is_valid, rej_reason = clean_text(text)
    if not is_valid:
        return {
            "input_text": text,
            "cleaned_text": cleaned,
            "predicted_category": "NEEDS_CLARIFICATION",
            "recommended_department": "NONE",
            "confidence": 0.0,
            "top_alternatives": [],
            "needs_clarification": True,
            "reason": f"Input failed validation: {rej_reason}",
            "human_confirmation_required": True,
        }

    vectorizer, classifier, dept_lookup = load_artifacts()
    X_vec = vectorizer.transform([cleaned])
    probs = classifier.predict_proba(X_vec)[0]
    classes = list(classifier.classes_)

    ranked = sorted(
        zip(classes, [float(p) for p in probs]),
        key=lambda item: item[1],
        reverse=True,
    )
    top_cat, top_prob = ranked[0]
    alternatives: List[Dict[str, Any]] = [
        {
            "category": cat,
            "department": dept_lookup.get(cat, "UNKNOWN"),
            "confidence": round(prob, 4),
        }
        for cat, prob in ranked[1 : 1 + top_k_alternatives]
    ]

    return {
        "input_text": text,
        "cleaned_text": cleaned,
        "predicted_category": top_cat,
        "recommended_department": dept_lookup.get(top_cat, "UNKNOWN"),
        "confidence": round(top_prob, 4),
        "top_alternatives": alternatives,
        "needs_clarification": top_prob < 0.35,
        "human_confirmation_required": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Predict UniGuide support category for a student complaint.")
    parser.add_argument("--text", type=str, required=True, help="Student complaint message.")
    parser.add_argument("--top-k", type=int, default=3, help="Number of top alternative categories to display.")
    args = parser.parse_args()

    result = predict_concern(args.text, top_k_alternatives=args.top_k)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
