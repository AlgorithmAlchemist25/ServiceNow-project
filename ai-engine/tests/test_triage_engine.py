"""Comprehensive automated tests for the UniGuide Intelligent AI Triage Engine."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = AI_ENGINE_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from response_schema import TriageResponse  # noqa: E402
from triage_config import HANDLING_STATES, load_department_catalog  # noqa: E402
from triage_engine import UniGuideTriageEngine  # noqa: E402


class _MockBadProbModel:
    """Mock classifier returning invalid probabilities or classes for failure-mode tests."""

    def __init__(self, probs: np.ndarray, classes: list[str]) -> None:
        self._probs = probs
        self.classes_ = np.array(classes)

    def predict_proba(self, X: object) -> np.ndarray:
        return np.array([self._probs])


class TestUniGuideTriageEngine(unittest.TestCase):
    """Test all 15 required triage scenarios, safety guards, and schema invariants."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = UniGuideTriageEngine()
        cls.dept_lookup, _ = load_department_catalog()

    def _assert_valid_schema(self, res: dict) -> TriageResponse:
        validated = TriageResponse.model_validate(res)
        self.assertTrue(validated.human_confirmation_required)
        return validated

    def test_01_empty_input(self) -> None:
        res = self.engine.triage("")
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "NEEDS_CLARIFICATION")
        self.assertTrue(v.needs_clarification)
        self.assertTrue(v.human_review_required)
        self.assertEqual(v.concerns, [])

    def test_02_whitespace_only_input(self) -> None:
        res = self.engine.triage("   \t\n  ")
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "NEEDS_CLARIFICATION")
        self.assertTrue(v.needs_clarification)
        self.assertEqual(v.concerns, [])

    def test_03_clear_academic_concern(self) -> None:
        res = self.engine.triage(
            "My attendance is below 75 percent and I need academic advising."
        )
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "SINGLE_CONCERN")
        self.assertEqual(v.concerns[0].category, "ACADEMIC_ADVISING")
        self.assertEqual(v.concerns[0].department, self.dept_lookup["ACADEMIC_ADVISING"])
        self.assertGreaterEqual(v.concerns[0].confidence, self.engine.config.min_confidence)

    def test_04_scholarship_concern(self) -> None:
        res = self.engine.triage("My scholarship has not been credited.")
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "SINGLE_CONCERN")
        self.assertEqual(v.concerns[0].category, "FINANCIAL_AID")
        self.assertEqual(v.concerns[0].department, "Scholarship Office")

    def test_05_fee_payment_concern(self) -> None:
        res = self.engine.triage(
            "I paid my semester fee yesterday but the receipt is not updated."
        )
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "SINGLE_CONCERN")
        self.assertEqual(v.concerns[0].category, "ACCOUNTS")
        self.assertEqual(v.concerns[0].department, "Accounts Office")

    def test_06_examination_concern(self) -> None:
        res = self.engine.triage("I cannot download my hall ticket for tomorrow exam.")
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "SINGLE_CONCERN")
        self.assertEqual(v.concerns[0].category, "EXAMINATION")
        self.assertEqual(v.concerns[0].department, "Examination Cell")

    def test_07_ambiguous_concern(self) -> None:
        for vague in ("I have a problem with my college.", "Help me asap."):
            res = self.engine.triage(vague)
            v = self._assert_valid_schema(res)
            self.assertEqual(v.status, "NEEDS_CLARIFICATION")
            self.assertTrue(v.needs_clarification)
            self.assertIsNotNone(v.clarification_question)
            self.assertEqual(v.concerns, [])

    def test_08_multiple_concerns(self) -> None:
        res = self.engine.triage("My scholarship is delayed and my attendance is low.")
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "MULTI_CONCERN")
        self.assertTrue(v.human_review_required)
        cats = [c.category for c in v.concerns]
        depts = [c.department for c in v.concerns]
        self.assertEqual(cats, ["FINANCIAL_AID", "ACADEMIC_ADVISING"])
        self.assertEqual(depts, ["Scholarship Office", "Academic Office"])

        # Unseparable ambiguous multi-concern must request clarification
        amb = self.engine.triage("I have two problems in college.")
        v_amb = self._assert_valid_schema(amb)
        self.assertEqual(v_amb.status, "NEEDS_CLARIFICATION")
        self.assertTrue(v_amb.needs_clarification)

    def test_09_out_of_scope_input(self) -> None:
        for oos_text in (
            "Write a poem about a mountain.",
            "Campus WiFi in C block is not working.",
        ):
            res = self.engine.triage(oos_text)
            v = self._assert_valid_schema(res)
            self.assertEqual(v.status, "OUT_OF_SCOPE")
            self.assertEqual(v.concerns, [])
            self.assertFalse(v.needs_clarification)

    def test_10_wellbeing_concern(self) -> None:
        res = self.engine.triage(
            "I am struggling emotionally and need someone to talk to."
        )
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "SINGLE_CONCERN")
        self.assertEqual(v.concerns[0].category, "WELLBEING_SUPPORT")
        self.assertEqual(v.concerns[0].department, "Counselling Centre")
        self.assertTrue(v.human_review_required)
        expl_low = v.concerns[0].explanation.lower()
        self.assertNotIn("diagnos", expl_low)
        self.assertNotIn("disorder", expl_low)

    def test_11_pii_handling(self) -> None:
        msg = "My scholarship has not been credited, email me at secret.student@uni.edu or +91 98765 43210."
        res = self.engine.triage(msg)
        v = self._assert_valid_schema(res)
        serialized = str(res)
        self.assertNotIn("secret.student@uni.edu", serialized)
        self.assertNotIn("98765 43210", serialized)
        self.assertIn(v.status, {"SINGLE_CONCERN", "NEEDS_CLARIFICATION"})

    def test_12_tanglish_input(self) -> None:
        res = self.engine.triage("Enaku scholarship innum credit aagala.")
        v = self._assert_valid_schema(res)
        self.assertEqual(v.status, "SINGLE_CONCERN")
        self.assertEqual(v.concerns[0].category, "FINANCIAL_AID")
        self.assertEqual(v.concerns[0].department, "Scholarship Office")

    def test_13_invalid_model_output(self) -> None:
        bad_cases = [
            _MockBadProbModel(np.array([np.nan, 0.5]), ["ACCOUNTS", "EXAMINATION"]),
            _MockBadProbModel(np.array([1.5, 1.0]), ["ACCOUNTS", "EXAMINATION"]),
            _MockBadProbModel(np.array([0.8, 0.2]), ["ACCOUNTS", "INVENTED_FAKE_CATEGORY"]),
            _MockBadProbModel(np.array([0.8]), ["ACCOUNTS", "EXAMINATION"]),
        ]
        for bad_clf in bad_cases:
            bad_engine = UniGuideTriageEngine(
                vectorizer=self.engine.vectorizer,
                classifier=bad_clf,
            )
            res = bad_engine.triage("My scholarship has not been credited.")
            v = self._assert_valid_schema(res)
            self.assertEqual(v.status, "NEEDS_CLARIFICATION")
            self.assertTrue(v.human_review_required)
            self.assertEqual(v.concerns, [])

    def test_14_department_mapping_integrity(self) -> None:
        expected_departments = {
            "ACADEMIC_ADVISING": "Academic Office",
            "LEARNING_SUPPORT": "Learning Support Centre",
            "FINANCIAL_AID": "Scholarship Office",
            "ACCOUNTS": "Accounts Office",
            "EXAMINATION": "Examination Cell",
            "ADMINISTRATION": "Administrative Office",
            "HOSTEL_SUPPORT": "Hostel Office",
            "TRANSPORT": "Transport Office",
            "WELLBEING_SUPPORT": "Counselling Centre",
        }
        for cat, dept in expected_departments.items():
            self.assertEqual(self.dept_lookup[cat], dept)
        for state in HANDLING_STATES:
            self.assertIn(self.dept_lookup[state], {"NONE", "MULTIPLE"})

    def test_15_consistent_response_schema_keys(self) -> None:
        expected_keys = {
            "status",
            "concerns",
            "needs_clarification",
            "clarification_question",
            "human_confirmation_required",
            "human_review_required",
            "message",
        }
        for sample in (
            "My scholarship has not been credited.",
            "I have a problem with my college.",
            "Write a poem about a mountain.",
            "My scholarship is delayed and my attendance is low.",
            "",
        ):
            res = self.engine.triage(sample)
            self.assertEqual(set(res.keys()), expected_keys)
            self._assert_valid_schema(res)


if __name__ == "__main__":
    unittest.main(verbosity=2)
