"""Automated unit & integration tests for the UniGuide baseline ML pipeline."""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

import joblib
import pandas as pd

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = AI_ENGINE_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from clean_data import run_pii_regression_tests  # noqa: E402
from predict_baseline import predict_concern  # noqa: E402
from train_baseline import APPROVED_CATEGORIES, load_and_verify_splits  # noqa: E402


class TestUniGuideBaseline(unittest.TestCase):
    """Verify split hygiene, artifacts, PII rules, and prediction contract."""

    def test_pii_regression_suite(self) -> None:
        res = run_pii_regression_tests()
        self.assertTrue(res["all_passed"], f"PII tests failed: {res}")

    def test_split_isolation_and_official_test_untouched(self) -> None:
        train_df, val_df, test_df, off_df = load_and_verify_splits()
        self.assertEqual(len(train_df), 209)
        self.assertEqual(len(val_df), 57)
        self.assertEqual(len(test_df), 51)
        self.assertEqual(len(off_df), 59)

        allowed = set(APPROVED_CATEGORIES)
        for df in (train_df, val_df, test_df):
            self.assertTrue(set(df["category"].unique()).issubset(allowed))
            self.assertTrue((df["concern_count"] == 1).all())

        official_sha = hashlib.sha256(
            (AI_ENGINE_ROOT / "dataset/processed/official_source_test.csv").read_bytes()
        ).hexdigest().upper()
        self.assertEqual(
            official_sha,
            "BA4475CFEEA658F51442D56930813457FC8A46FE14D7E426B66DB22CD97990C0",
        )

    def test_saved_artifacts_and_reports_exist(self) -> None:
        required_files = [
            AI_ENGINE_ROOT / "models/tfidf_vectorizer.joblib",
            AI_ENGINE_ROOT / "models/logistic_regression.joblib",
            AI_ENGINE_ROOT / "reports/baseline_evaluation.md",
            AI_ENGINE_ROOT / "reports/classification_report.csv",
            AI_ENGINE_ROOT / "reports/confusion_matrix.csv",
            AI_ENGINE_ROOT / "reports/training_summary.json",
        ]
        for path in required_files:
            self.assertTrue(path.exists(), f"Missing required output: {path}")

        vec = joblib.load(AI_ENGINE_ROOT / "models/tfidf_vectorizer.joblib")
        clf = joblib.load(AI_ENGINE_ROOT / "models/logistic_regression.joblib")
        self.assertEqual(len(clf.classes_), 9)
        self.assertGreater(len(vec.vocabulary_), 100)

        summary = json.loads((AI_ENGINE_ROOT / "reports/training_summary.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["production_ready"])

    def test_prediction_contract_english_and_tanglish(self) -> None:
        samples = [
            ("My scholarship money has not been credited to my bank account yet.", "FINANCIAL AID"),
            ("Hall ticket not generated on the portal and exam is tomorrow.", "EXAMINATION"),
            ("Hostel room la water supply varala 2 days ah.", "HOSTEL SUPPORT"),
            ("Enaku semester fee receipt venum accounts office la.", "ACCOUNTS"),
        ]
        for text, expected_cat in samples:
            res = predict_concern(text, top_k_alternatives=3)
            self.assertIn(res["predicted_category"], APPROVED_CATEGORIES)
            self.assertEqual(res["predicted_category"], expected_cat)
            self.assertTrue(res["recommended_department"])
            self.assertGreater(res["confidence"], 0.0)
            self.assertLessEqual(res["confidence"], 1.0)
            self.assertEqual(len(res["top_alternatives"]), 3)
            self.assertTrue(res["human_confirmation_required"])

    def test_empty_input_requests_clarification(self) -> None:
        res = predict_concern("   ")
        self.assertEqual(res["predicted_category"], "NEEDS_CLARIFICATION")
        self.assertEqual(res["recommended_department"], "NONE")
        self.assertTrue(res["needs_clarification"])
        self.assertTrue(res["human_confirmation_required"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
