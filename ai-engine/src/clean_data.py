"""Text cleaning and PII sanitization utilities for the UniGuide AI dataset pipeline.

Rules enforced:
- Preserve original text separately; normalize whitespace cleanly.
- Preserve meaningful punctuation and negation words ('not', 'never', 'no', 'failed', 'unable').
- Preserve Tamil-English transliterated expressions without aggressive filtering.
- Mask or remove emails, phone numbers, URLs, and personal IDs using bounded patterns
  that never corrupt legitimate phrases ('student ID card') or Tanglish verbs ('panrathu').
- Remove empty or corrupted records safely and log exclusion reasons.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Tuple

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?(?:\d{3,4}[\s.-]?\d{4}|\d{5}[\s.-]?\d{5})(?!\d)"
)
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)

# Bounded personal identifier patterns:
# 1. Explicit roll/registration/student ID followed by separator/space AND a token containing digits.
ROLL_OR_STUDENT_ID_RE = re.compile(
    r"\b(?:roll\s*no|reg(?:istration)?\s*no|student\s*id)\s*(?:[:#-]\s*|\s+is\s+|\s+)(?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]{4,}\b",
    re.IGNORECASE,
)
# 2. Explicit Aadhaar or SSN numbers
AADHAAR_OR_SSN_RE = re.compile(
    r"\b(?:aadhaar\s*[:#-]?\s*\d{4}[\s-]?\d{4}[\s-]?\d{4}|ssn\s*[:#-]?\s*\d{3}-\d{2}-\d{4})\b",
    re.IGNORECASE,
)
# 3. Indian PAN card format (strict uppercase 5 letters + 4 digits + 1 letter) or labeled PAN with separator
PAN_ID_RE = re.compile(
    r"(?:\bpan(?:\s*(?:no|number|card))?\s*[:#-]\s*[A-Z0-9]{8,12}\b|\b[A-Z]{5}\d{4}[A-Z]\b)"
)

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
WHITESPACE_RE = re.compile(r"\s+")
ONLY_PUNCT_RE = re.compile(r"^[\W_]+$", re.UNICODE)


def mask_pii(text: str) -> Tuple[str, bool]:
    """Mask inline emails, phone numbers, URLs, and bounded personal IDs.

    Returns (sanitized_text, pii_found_flag).
    """
    original = text
    sanitized = EMAIL_RE.sub("[EMAIL]", text)
    sanitized = URL_RE.sub("[URL]", sanitized)
    sanitized = ROLL_OR_STUDENT_ID_RE.sub("[ID_REDACTED]", sanitized)
    sanitized = AADHAAR_OR_SSN_RE.sub("[ID_REDACTED]", sanitized)
    sanitized = PAN_ID_RE.sub("[ID_REDACTED]", sanitized)
    sanitized = PHONE_RE.sub("[PHONE]", sanitized)
    return sanitized, (sanitized != original)


def clean_text(raw_text: object) -> Tuple[str, bool, str]:
    """Clean a single text value while preserving negation, punctuation, and Tanglish.

    Returns (cleaned_text, is_valid, rejection_reason).
    """
    if raw_text is None or (isinstance(raw_text, float) and str(raw_text) == "nan"):
        return "", False, "empty_or_null"

    text = str(raw_text)
    if text.strip().lower() in ("", "nan", "none", "null", "n/a"):
        return "", False, "empty_or_placeholder"

    # Normalize Unicode compatibility characters (e.g. non-breaking hyphen, fullwidth chars)
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = CONTROL_CHARS_RE.sub(" ", text)

    # Mask inline PII before whitespace normalization
    text, _ = mask_pii(text)
    text = WHITESPACE_RE.sub(" ", text).strip()

    if not text or len(text) < 3:
        return text, False, "too_short_or_empty"

    if ONLY_PUNCT_RE.match(text):
        return text, False, "punctuation_only"

    # Check for corrupted replacement-character floods
    if text.count("\ufffd") >= 2:
        return text, False, "corrupted_encoding"

    return text, True, ""


def normalize_for_matching(text: str) -> str:
    """Create a lowercase normalized form for exact duplicate detection."""
    cleaned = WHITESPACE_RE.sub(" ", str(text).strip().lower())
    return cleaned


def run_pii_regression_tests() -> Dict[str, Any]:
    """Run regression tests verifying false positives are fixed and true PII is still masked."""
    false_positive_cases = [
        ("tanglish_panrathu", "Enaku assignment report eppadi write panrathu nu konjam guidance venum."),
        ("tanglish_pannunga", "Sir konjam help pannunga urgent ah."),
        ("tanglish_panniten", "Naan semester fee pay panniten, aana portal la innum unpaid nu kaatuthu."),
        ("tanglish_pannanum", "Hostel la room allocation innum kedaikala, plus bus pass cancel pannanum."),
        ("tanglish_pannalam", "Enoda faculty advisor kitta subject change pathi pesanum, eppo meet pannalam?"),
        ("tanglish_pannikalam", "Degree completion certificate eppo collect pannikalam admin office la?"),
        ("phrase_student_id_card", "Lost my student ID card and my bus pass was inside the same wallet."),
        ("phrase_id_card_application", "Where do I submit my ID card application form?"),
        ("phrase_id_card_not_received", "New student ID card not received for lateral entry batch."),
        ("course_code_not_phone", "In the CSE 1206 course, classes end early and fee is Rs. 12,000."),
    ]

    true_positive_cases = [
        ("email", "Contact me at student.help99@university.edu for details.", "[EMAIL]"),
        ("phone", "Please call me on +91 98765 43210 regarding hostel.", "[PHONE]"),
        ("student_id_num", "My student ID: 2024CSE089 is blocked on the portal.", "[ID_REDACTED]"),
        ("roll_no", "Roll No 22BCE1045 attendance is missing.", "[ID_REDACTED]"),
        ("reg_no", "Registration No: 2023-ENG-4412 hall ticket error.", "[ID_REDACTED]"),
        ("pan_card", "My PAN is ABCDE1234F for scholarship KYC.", "[ID_REDACTED]"),
        ("aadhaar", "Aadhaar: 1234 5678 9012 verification pending.", "[ID_REDACTED]"),
        ("url", "Check https://example.edu/private/token=123 for form.", "[URL]"),
    ]

    results: List[Dict[str, Any]] = []
    passed = 0
    failed = 0

    for name, inp in false_positive_cases:
        out, pii_flag = mask_pii(inp)
        ok = (out == inp) and (not pii_flag)
        if ok:
            passed += 1
        else:
            failed += 1
        results.append({"test": f"no_false_positive_{name}", "passed": ok, "input": inp, "output": out})

    for name, inp, expected_token in true_positive_cases:
        out, pii_flag = mask_pii(inp)
        ok = (expected_token in out) and pii_flag
        if ok:
            passed += 1
        else:
            failed += 1
        results.append({"test": f"masks_{name}", "passed": ok, "input": inp, "output": out})

    return {
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "all_passed": failed == 0,
        "cases": results,
    }


if __name__ == "__main__":
    report = run_pii_regression_tests()
    print(f"PII Regression Tests: {report['passed']}/{report['total']} passed (all_passed={report['all_passed']})")
    if not report["all_passed"]:
        for c in report["cases"]:
            if not c["passed"]:
                print("  FAILED:", c)
