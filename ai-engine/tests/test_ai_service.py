"""Automated integration tests for UniGuideAIService (Task 2)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
if str(AI_ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ENGINE_ROOT))

from src.ai_service import (  # noqa: E402
    AIServiceInitializationError,
    UniGuideAIService,
    serialize_response,
)
from src.response_schema import TriageResponse  # noqa: E402
from src.triage_config import TriageConfig  # noqa: E402


class TestUniGuideAIService(unittest.TestCase):
    """Verify reusable backend service wrapper, clarification flow, and error handling."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.service = UniGuideAIService()

    def test_01_service_initialization_loads_once(self) -> None:
        self.assertIsNotNone(self.service.engine)
        self.assertIsNotNone(self.service.engine.vectorizer)
        self.assertIsNotNone(self.service.engine.classifier)

    def test_02_successful_scholarship_prediction(self) -> None:
        result = self.service.analyze_concern("My scholarship has not been credited.")
        validated = TriageResponse.model_validate(result)
        self.assertEqual(validated.status, "SINGLE_CONCERN")
        self.assertEqual(validated.concerns[0].category, "FINANCIAL_AID")
        self.assertEqual(validated.concerns[0].department, "Scholarship Office")
        self.assertTrue(validated.human_confirmation_required)

    def test_03_successful_academic_prediction(self) -> None:
        result = self.service.analyze_concern(
            "My attendance is below 75 percent and I need academic advising."
        )
        validated = TriageResponse.model_validate(result)
        self.assertEqual(validated.status, "SINGLE_CONCERN")
        self.assertEqual(validated.concerns[0].category, "ACADEMIC_ADVISING")
        self.assertEqual(validated.concerns[0].department, "Academic Office")

    def test_04_multiple_consecutive_requests(self) -> None:
        queries = [
            ("My scholarship has not been credited.", "SINGLE_CONCERN", "FINANCIAL_AID"),
            ("I paid my semester fee yesterday but the receipt is not updated.", "SINGLE_CONCERN", "ACCOUNTS"),
            ("I cannot download my hall ticket for tomorrow exam.", "SINGLE_CONCERN", "EXAMINATION"),
            ("I have a problem with my college.", "NEEDS_CLARIFICATION", None),
            ("Write a poem about a mountain.", "OUT_OF_SCOPE", None),
        ]
        for text, expected_status, expected_cat in queries:
            res = self.service.analyze_concern(text)
            validated = TriageResponse.model_validate(res)
            self.assertEqual(validated.status, expected_status)
            if expected_cat:
                self.assertEqual(validated.concerns[0].category, expected_cat)

    def test_05_json_serialization(self) -> None:
        dict_res = self.service.analyze_concern("My scholarship has not been credited.")
        json_str = json.dumps(dict_res)
        self.assertIsInstance(json_str, str)
        decoded = json.loads(json_str)
        self.assertEqual(decoded["status"], "SINGLE_CONCERN")

        model_res = self.service.analyze_concern_model("My scholarship has not been credited.")
        self.assertIsInstance(model_res, TriageResponse)
        dumped = serialize_response(model_res)
        self.assertEqual(dumped["concerns"][0]["department"], "Scholarship Office")

    def test_06_empty_input(self) -> None:
        res = self.service.analyze_concern("")
        validated = TriageResponse.model_validate(res)
        self.assertEqual(validated.status, "NEEDS_CLARIFICATION")
        self.assertTrue(validated.needs_clarification)
        self.assertEqual(validated.concerns, [])

    def test_07_whitespace_only_input(self) -> None:
        res = self.service.analyze_concern("   \t\n  ")
        validated = TriageResponse.model_validate(res)
        self.assertEqual(validated.status, "NEEDS_CLARIFICATION")
        self.assertTrue(validated.needs_clarification)

    def test_08_invalid_input_type(self) -> None:
        for bad_input in (None, 12345, ["list"], {"concern": "text"}):
            res = self.service.analyze_concern(bad_input)
            validated = TriageResponse.model_validate(res)
            self.assertEqual(validated.status, "NEEDS_CLARIFICATION")
            self.assertTrue(validated.needs_clarification)
            self.assertTrue(validated.human_review_required)
            self.assertEqual(validated.concerns, [])

        # Invalid clarification_answer type also handled safely
        res2 = self.service.analyze_concern("My scholarship is delayed.", clarification_answer=999)  # type: ignore[arg-type]
        validated2 = TriageResponse.model_validate(res2)
        self.assertEqual(validated2.status, "NEEDS_CLARIFICATION")

    def test_09_model_initialization_failure_exposes_root_cause(self) -> None:
        bad_cfg = TriageConfig(
            vectorizer_path=AI_ENGINE_ROOT / "models" / "does_not_exist_vec.joblib",
            classifier_path=AI_ENGINE_ROOT / "models" / "does_not_exist_clf.joblib",
        )
        with self.assertRaises(AIServiceInitializationError) as ctx:
            UniGuideAIService(config=bad_cfg)
        self.assertIsNotNone(ctx.exception.__cause__)
        self.assertIn("does_not_exist_vec.joblib", str(ctx.exception))

    def test_10_clarification_support_and_schema_invariants(self) -> None:
        # Initial ambiguous concern -> NEEDS_CLARIFICATION
        first = self.service.analyze_concern("I have a problem with my college.")
        self.assertEqual(first["status"], "NEEDS_CLARIFICATION")

        # Follow-up with clarification_answer -> resolved SINGLE_CONCERN
        resolved = self.service.analyze_concern(
            concern="I have a problem with my college.",
            clarification_answer="My scholarship has not been credited.",
        )
        validated = TriageResponse.model_validate(resolved)
        self.assertEqual(validated.status, "SINGLE_CONCERN")
        self.assertEqual(validated.concerns[0].category, "FINANCIAL_AID")
        self.assertEqual(validated.concerns[0].department, "Scholarship Office")
        self.assertTrue(validated.human_confirmation_required)


if __name__ == "__main__":
    unittest.main(verbosity=2)
