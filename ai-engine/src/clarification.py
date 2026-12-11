"""Explainable recommendation narratives and clarification questions for UniGuide."""

from __future__ import annotations

from typing import Dict, List

try:
    from .confidence import ConfidenceAssessment
except ImportError:
    from confidence import ConfidenceAssessment

CATEGORY_PLAIN_DESCRIPTIONS: Dict[str, str] = {
    "ACADEMIC_ADVISING": "academic advising, attendance, or course registration",
    "LEARNING_SUPPORT": "subject tutoring, study guidance, or assignment help",
    "FINANCIAL_AID": "scholarship status, financial aid, or disbursement",
    "ACCOUNTS": "tuition/fee payment, receipts, or account balance",
    "EXAMINATION": "examinations, hall tickets, results, or revaluation",
    "ADMINISTRATION": "student ID cards, bonafide certificates, or official records",
    "HOSTEL_SUPPORT": "hostel room allocation, water supply, or maintenance",
    "TRANSPORT": "campus bus routes, timings, or bus pass issues",
    "WELLBEING_SUPPORT": "personal wellbeing support or speaking with a campus counsellor",
}


def build_concern_explanation(
    category: str,
    department: str,
    clause_text: str,
    assessment: ConfidenceAssessment,
) -> str:
    """Create a grounded, non-diagnostic explanation for a recommended department."""
    topic = CATEGORY_PLAIN_DESCRIPTIONS.get(category, "university student support")
    snippet = clause_text.strip()
    if len(snippet) > 90:
        snippet = snippet[:87].rstrip() + "..."

    if category == "WELLBEING_SUPPORT":
        return (
            f"The message ('{snippet}') asks for personal or emotional support. "
            f"Routing safely to human support at {department} without automated assessment "
            f"(model confidence {assessment.top_confidence:.2f})."
        )

    return (
        f"Matched phrasing related to {topic} in '{snippet}' "
        f"(confidence {assessment.top_confidence:.2f}, margin {assessment.margin:.2f}), "
        f"pointing to {department}."
    )


def build_clarification_question(
    cleaned_text: str,
    assessment: ConfidenceAssessment | None = None,
    dept_lookup: Dict[str, str] | None = None,
    ambiguous_multi: bool = False,
) -> str:
    """Generate a targeted follow-up question when input is empty, vague, or uncertain."""
    if not cleaned_text:
        return (
            "Could you describe your concern so I can recommend the right university department "
            "(for example: fees, scholarships, exams, attendance, hostel, transport, documents, learning support, or counselling)?"
        )

    if ambiguous_multi:
        return (
            "It sounds like you may have more than one concern. Could you list each issue separately "
            "(for example, scholarship/fees, exams, attendance, hostel, or transport) so I can route each one accurately?"
        )

    if assessment and assessment.is_valid_output and assessment.ranked_predictions and dept_lookup:
        top1_cat, top1_p = assessment.ranked_predictions[0]
        top2_cat, top2_p = assessment.ranked_predictions[1] if len(assessment.ranked_predictions) > 1 else ("", 0.0)
        if top1_p >= 0.20 and top2_p >= 0.14 and (top1_p - top2_p) < 0.08 and top2_cat:
            d1 = dept_lookup.get(top1_cat, top1_cat)
            d2 = dept_lookup.get(top2_cat, top2_cat)
            t1 = CATEGORY_PLAIN_DESCRIPTIONS.get(top1_cat, top1_cat)
            t2 = CATEGORY_PLAIN_DESCRIPTIONS.get(top2_cat, top2_cat)
            return (
                f"Your message could relate to {t1} ({d1}) or {t2} ({d2}). "
                "Could you clarify which specific issue you need help with?"
            )

    return (
        "Could you share a little more detail about your concern — such as whether it involves "
        "fees/accounts, scholarships, exams/hall tickets, attendance/courses, hostel, transport, "
        "certificates/ID cards, study support, or counselling?"
    )
