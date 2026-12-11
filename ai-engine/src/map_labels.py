"""Conservative label mapping and unified schema construction for UniGuide.

Reads raw datasets, applies cleaning + PII masking, maps eligible records
into the unified UniGuide schema using context-aware, word-boundary rules,
filters Banking77 noise conservatively, and logs every excluded record.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

from clean_data import clean_text

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = AI_ENGINE_ROOT / "dataset" / "raw"
MAPPINGS_DIR = AI_ENGINE_ROOT / "dataset" / "mappings"
PROCESSED_DIR = AI_ENGINE_ROOT / "dataset" / "processed"
REPORTS_DIR = AI_ENGINE_ROOT / "dataset" / "reports"

UNIFIED_COLUMNS = [
    "record_id",
    "text",
    "category",
    "department",
    "severity",
    "source",
    "source_id",
    "original_category",
    "original_department",
    "is_synthetic",
    "review_status",
    "concern_count",
    "group_id",
    "license_status",
    "original_text",
    "source_split",
    "mapping_note",
    "detected_concerns",
]

BANKING_RELEVANT_INTENTS = {
    "pending_transfer",
    "failed_transfer",
    "transfer_not_received_by_recipient",
    "balance_not_updated_after_bank_transfer",
    "Refund_not_showing_up",
    "extra_charge_on_statement",
    "transaction_charged_twice",
    "declined_transfer",
}

BANKING_EXCLUDE_TERMS_RE = re.compile(
    r"(?:\$|£|€|"
    r"\b(?:sepa|swift|vacation|holiday|hotel|flight|airline|merchant|"
    r"buy|buying|bought|purchase|purchased|item|seller|place|shopping|store|"
    r"amazon|uber|friend|person|family|wife|husband|card|atm|pin|cash|"
    r"cheque|check deposit|crypto|bitcoin|apple pay|google pay|"
    r"uk|france|eu|international|euro|eur|gbp|usd|dollar|pound|survey|app)\b|"
    r"transfers can take up to|please confirm that you've entered|post to my account)",
    re.IGNORECASE,
)

BANKING_MAX_PER_INTENT = 3

STUDENT_HELP_LABELS = {
    0: "learning_help",
    1: "project_help",
    2: "technical_issue",
    3: "attendance_issue",
    4: "general_guidance",
}

EXAM_WORD_RE = re.compile(
    r"\b(?:improvement exam|grade point|quiz|quizzes|exam|exams|result|results)\b",
    re.IGNORECASE,
)
TECH_RESULT_WORD_RE = re.compile(r"\b(?:result|results|iums)\b", re.IGNORECASE)
TECH_HARDWARE_RE = re.compile(r"\b(?:hdmi|projector|projectors|wifi|wi-fi|lab|computers|microphone)\b", re.IGNORECASE)
ADVISING_WORD_RE = re.compile(
    r"\b(?:adviser|advisor|supervisor|attendance|registration|course|withdrawal)\b",
    re.IGNORECASE,
)
PRAYER_LUNCH_RE = re.compile(r"\b(?:prayer|prayers|lunch)\b", re.IGNORECASE)


def load_department_lookup() -> Dict[str, str]:
    """Load UniGuide category/state -> department lookup from department_mapping.json."""
    with (MAPPINGS_DIR / "department_mapping.json").open("r", encoding="utf-8") as f:
        data = json.load(f)
    lookup: Dict[str, str] = {}
    for cat, info in data["categories"].items():
        lookup[cat] = info["department"]
    for state, info in data["handling_states"].items():
        lookup[state] = info["department"]
    return lookup


def _map_university_complaint_row(row: pd.Series, cleaned_text: str) -> Tuple[str, str, str, int, str]:
    """Apply conservative context-aware mapping to one university_complaints row.

    Returns:
        (target_category, review_status, mapping_note, concern_count, detected_concerns)
    """
    orig_cat = str(row.get("Category", "")).strip()
    primary_dept = str(row.get("Primary_Department", "")).strip()
    aspects = str(row.get("Aspects", "")).strip()
    lower = cleaned_text.lower()

    if orig_cat == "Finance":
        # Issue 2C: uc_train_328 touches both Financial Aid (Scholarship) and Accounts (Fee statements)
        if "scholarship" in lower and ("fee statement" in lower or "fee" in lower):
            return (
                "MULTI_CONCERN",
                "reviewed_multi_concern_ambiguity",
                "Touches both Financial Aid (Scholarship Office) and Accounts (fee statements); preserved as multi-concern.",
                2,
                "FINANCIAL AID -> Scholarship Office | ACCOUNTS -> Accounts Office",
            )
        if "scholarship" in lower:
            return "FINANCIAL AID", "reviewed", "Finance text explicitly mentions scholarship.", 1, "FINANCIAL AID"
        if "studentship certificate" in lower or "bonafide" in lower or primary_dept == "Registrar":
            return "ADMINISTRATION", "reviewed", "Registrar/certificate fee complaint mapped to Administration.", 1, "ADMINISTRATION"
        # Issue 2D: bKash / Nagad vendor availability suggestions are campus facility suggestions, not Accounts fee/ledger issues
        if "bkash" in lower or "nagad" in lower or "merchant" in lower:
            return (
                "OUT_OF_SCOPE",
                "reviewed",
                "Campus mobile-banking merchant suggestion is a campus vendor request rather than a student fee/accounts issue.",
                1,
                "OUT_OF_SCOPE",
            )
        if "organizer" in lower and "event" in lower:
            return "OUT_OF_SCOPE", "reviewed", "Student event organizer fee is outside Accounts Office scope.", 1, "OUT_OF_SCOPE"
        return "ACCOUNTS", "reviewed", "University fee/payment/refund/receipt complaint mapped to Accounts.", 1, "ACCOUNTS"

    if orig_cat == "Academic":
        # Issue 2B: Prayer/lunch routine policy is institutional scheduling, not Academic Advising
        if PRAYER_LUNCH_RE.search(lower):
            return (
                "OUT_OF_SCOPE",
                "reviewed",
                "Institutional routine prayer/lunch break policy is outside individual Academic Advising scope.",
                1,
                "OUT_OF_SCOPE",
            )
        if any(
            kw in lower
            for kw in (
                "semester break",
                "shapa",
                "qualified teachers",
                "research facilities",
                "experienced professors",
                "group members",
                "forming groups",
                "teacher's evaluation",
                "classes are frequently ended",
            )
        ):
            return (
                "NEEDS_CLARIFICATION",
                "pending_review",
                "General institutional/faculty feedback; held for review rather than forced into Advising/Exam.",
                1,
                "NEEDS_CLARIFICATION",
            )
        if EXAM_WORD_RE.search(lower):
            return "EXAMINATION", "reviewed", "Academic complaint about exams, quizzes, or grades mapped to Examination.", 1, "EXAMINATION"
        if ADVISING_WORD_RE.search(lower):
            return "ACADEMIC ADVISING", "reviewed", "Academic advising/supervisor/course complaint mapped to Academic Advising.", 1, "ACADEMIC ADVISING"
        return "NEEDS_CLARIFICATION", "pending_review", "Ambiguous academic complaint held for manual review.", 1, "NEEDS_CLARIFICATION"

    if orig_cat == "Technical":
        if "bus" in lower or primary_dept == "Transport & Parking":
            return "TRANSPORT", "reviewed", "Bus tracking/routing complaint mapped to Transport.", 1, "TRANSPORT"
        # Issue 2A: Word-boundary check + exclude classroom AV/IT hardware (HDMI/projector/wifi/lab)
        if TECH_RESULT_WORD_RE.search(lower) and not TECH_HARDWARE_RE.search(lower) and "examination" in aspects.lower():
            return "EXAMINATION", "reviewed", "Result publication access issue mapped to Examination.", 1, "EXAMINATION"
        return "OUT_OF_SCOPE", "reviewed", "Campus IT/WiFi/projector/HDMI/lab hardware issue is outside current 9-category UniGuide scope.", 1, "OUT_OF_SCOPE"

    if orig_cat == "Infrastructure":
        if any(kw in lower for kw in ("hostel", "dorm", "hostel room", "warden")):
            return "HOSTEL SUPPORT", "reviewed", "Hostel-specific infrastructure complaint mapped to Hostel Support.", 1, "HOSTEL SUPPORT"
        if primary_dept == "Transport & Parking" or "parking" in lower:
            return (
                "NEEDS_CLARIFICATION",
                "pending_review",
                "Campus parking complaint; needs university routing confirmation for Transport Office.",
                1,
                "NEEDS_CLARIFICATION",
            )
        return "OUT_OF_SCOPE", "reviewed", "Non-hostel campus facility maintenance is outside current 9-category UniGuide scope.", 1, "OUT_OF_SCOPE"

    if orig_cat == "Administrative":
        if any(kw in lower for kw in ("certificate", "id card", "transcript", "bonafide", "student record")):
            return "ADMINISTRATION", "reviewed", "Official document/certificate request mapped to Administration.", 1, "ADMINISTRATION"
        if "proctorial" in primary_dept.lower() or "counsel" in str(row.get("Responsible_Departments", "")).lower():
            return (
                "NEEDS_CLARIFICATION",
                "pending_review",
                "Sensitive student conduct/safety complaint requiring human proctorial/counselling review.",
                1,
                "NEEDS_CLARIFICATION",
            )
        return "OUT_OF_SCOPE", "reviewed", "General campus facility/canteen/prayer-room/library request is outside current 9-category scope.", 1, "OUT_OF_SCOPE"

    return "UNKNOWN", "pending_review", f"Unrecognized university_complaints category: {orig_cat}", 1, "UNKNOWN"


def process_university_complaints(
    dept_lookup: Dict[str, str],
    excluded_logs: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Process university_complaints train and test splits separately."""
    src_dir = RAW_DIR / "university_complaints"
    train_records: List[Dict[str, Any]] = []
    official_test_records: List[Dict[str, Any]] = []

    for split_name in ("train", "test"):
        csv_path = src_dir / f"{split_name}.csv"
        if not csv_path.exists():
            print(f"  [WARNING] Missing {csv_path}")
            continue
        df = pd.read_csv(csv_path)
        for idx, row in df.iterrows():
            raw_text = row.get("Complaint_Description", "")
            cleaned, is_valid, rej_reason = clean_text(raw_text)
            src_id = str(row.get("ID", f"{split_name}_{idx}"))
            if not is_valid:
                excluded_logs.append(
                    {
                        "source": "university_complaints",
                        "source_split": split_name,
                        "source_id": src_id,
                        "original_category": str(row.get("Category", "")),
                        "exclusion_reason": f"text_cleaning_rejected:{rej_reason}",
                        "original_text_preview": str(raw_text)[:120],
                    }
                )
                continue

            target_cat, review_status, note, concern_cnt, detected = _map_university_complaint_row(row, cleaned)
            grp_val = row.get("Complaint_Group_ID")
            group_id = f"uc_grp_{int(grp_val)}" if pd.notna(grp_val) else f"uc_row_{src_id}"
            sev = str(row.get("Severity", "UNKNOWN")).strip() or "UNKNOWN"
            orig_dept = str(row.get("Primary_Department", "")).strip()
            resp_dept = str(row.get("Responsible_Departments", "")).strip()
            if resp_dept and resp_dept != orig_dept:
                orig_dept = f"{orig_dept} ({resp_dept})" if orig_dept else resp_dept

            record = {
                "record_id": f"uc_{split_name}_{src_id}",
                "text": cleaned,
                "category": target_cat,
                "department": dept_lookup.get(target_cat, "NONE"),
                "severity": sev,
                "source": "university_complaints",
                "source_id": src_id,
                "original_category": str(row.get("Category", "")),
                "original_department": orig_dept or "UNKNOWN",
                "is_synthetic": False,
                "review_status": review_status,
                "concern_count": concern_cnt,
                "group_id": group_id,
                "license_status": "approved_cc_by_4_0_with_attribution",
                "original_text": str(raw_text),
                "source_split": split_name,
                "mapping_note": note,
                "detected_concerns": detected,
            }
            if split_name == "test":
                official_test_records.append(record)
            else:
                train_records.append(record)

    return train_records, official_test_records


def process_student_help(excluded_logs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Log student_help records as excluded due to unclear dataset license."""
    src_dir = RAW_DIR / "student_help"
    for split_name in ("train", "validation", "test"):
        csv_path = src_dir / f"{split_name}.csv"
        if not csv_path.exists():
            continue
        df = pd.read_csv(csv_path)
        for idx, row in df.iterrows():
            raw_lbl = row.get("label", "")
            lbl_name = STUDENT_HELP_LABELS.get(int(raw_lbl), str(raw_lbl)) if pd.notna(raw_lbl) else "UNKNOWN"
            excluded_logs.append(
                {
                    "source": "student_help",
                    "source_split": split_name,
                    "source_id": f"{split_name}_{idx}",
                    "original_category": f"{raw_lbl} ({lbl_name})",
                    "exclusion_reason": "unclear_dataset_license_no_redistribution",
                    "original_text_preview": str(row.get("text", ""))[:120],
                }
            )
    return []


def process_banking77(
    dept_lookup: Dict[str, str],
    excluded_logs: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], pd.DataFrame]:
    """Selectively map clean, university-compatible financial-language rows from banking77."""
    src_dir = RAW_DIR / "banking77"
    selected: List[Dict[str, Any]] = []
    intent_counts: Dict[str, int] = {k: 0 for k in BANKING_RELEVANT_INTENTS}
    filter_stats: Dict[str, Dict[str, int]] = {}

    def _bump(intent: str, field: str) -> None:
        if intent not in filter_stats:
            filter_stats[intent] = {
                "intent": intent,
                "total_rows": 0,
                "train_candidates": 0,
                "retained": 0,
                "excluded_irrelevant_intent": 0,
                "excluded_test_split": 0,
                "excluded_cleaning": 0,
                "excluded_domain_noise": 0,
                "excluded_length": 0,
                "excluded_cap": 0,
            }
        filter_stats[intent][field] += 1

    for split_name in ("train", "test"):
        csv_path = src_dir / f"{split_name}.csv"
        if not csv_path.exists():
            continue
        df = pd.read_csv(csv_path)
        for idx, row in df.iterrows():
            intent = str(row.get("label_name", row.get("label", ""))).strip()
            raw_text = row.get("text", "")
            src_id = f"{split_name}_{idx}"
            _bump(intent, "total_rows")

            if intent not in BANKING_RELEVANT_INTENTS:
                _bump(intent, "excluded_irrelevant_intent")
                excluded_logs.append(
                    {
                        "source": "banking77",
                        "source_split": split_name,
                        "source_id": src_id,
                        "original_category": intent,
                        "exclusion_reason": "irrelevant_banking_intent",
                        "original_text_preview": str(raw_text)[:120],
                    }
                )
                continue

            if split_name != "train":
                _bump(intent, "excluded_test_split")
                excluded_logs.append(
                    {
                        "source": "banking77",
                        "source_split": split_name,
                        "source_id": src_id,
                        "original_category": intent,
                        "exclusion_reason": "banking77_test_split_not_needed_for_supplementary_pool",
                        "original_text_preview": str(raw_text)[:120],
                    }
                )
                continue

            _bump(intent, "train_candidates")
            cleaned, is_valid, rej_reason = clean_text(raw_text)
            if not is_valid:
                _bump(intent, "excluded_cleaning")
                excluded_logs.append(
                    {
                        "source": "banking77",
                        "source_split": split_name,
                        "source_id": src_id,
                        "original_category": intent,
                        "exclusion_reason": f"text_cleaning_rejected:{rej_reason}",
                        "original_text_preview": str(raw_text)[:120],
                    }
                )
                continue

            if BANKING_EXCLUDE_TERMS_RE.search(cleaned):
                _bump(intent, "excluded_domain_noise")
                excluded_logs.append(
                    {
                        "source": "banking77",
                        "source_split": split_name,
                        "source_id": src_id,
                        "original_category": intent,
                        "exclusion_reason": "banking_specific_retail_currency_or_faq_noise",
                        "original_text_preview": cleaned[:120],
                    }
                )
                continue

            if len(cleaned) < 18 or len(cleaned) > 180:
                _bump(intent, "excluded_length")
                excluded_logs.append(
                    {
                        "source": "banking77",
                        "source_split": split_name,
                        "source_id": src_id,
                        "original_category": intent,
                        "exclusion_reason": "length_outside_supplementary_window",
                        "original_text_preview": cleaned[:120],
                    }
                )
                continue

            if intent_counts[intent] >= BANKING_MAX_PER_INTENT:
                _bump(intent, "excluded_cap")
                excluded_logs.append(
                    {
                        "source": "banking77",
                        "source_split": split_name,
                        "source_id": src_id,
                        "original_category": intent,
                        "exclusion_reason": "supplementary_cap_reached_to_prevent_domain_skew",
                        "original_text_preview": cleaned[:120],
                    }
                )
                continue

            intent_counts[intent] += 1
            _bump(intent, "retained")
            selected.append(
                {
                    "record_id": f"b77_{src_id}",
                    "text": cleaned,
                    "category": "ACCOUNTS",
                    "department": dept_lookup["ACCOUNTS"],
                    "severity": "UNKNOWN",
                    "source": "banking77",
                    "source_id": src_id,
                    "original_category": intent,
                    "original_department": "UNKNOWN",
                    "is_synthetic": False,
                    "review_status": "reviewed_supplementary_domain",
                    "concern_count": 1,
                    "group_id": f"b77_row_{src_id}",
                    "license_status": "approved_cc_by_4_0_banking_domain_supplementary",
                    "original_text": str(raw_text),
                    "source_split": split_name,
                    "mapping_note": f"Supplementary banking-domain phrasing ({intent}) mapped to Accounts.",
                    "detected_concerns": "ACCOUNTS",
                }
            )

    filter_df = pd.DataFrame(sorted(filter_stats.values(), key=lambda d: (-d["retained"], d["intent"])))
    return selected, filter_df


def process_customer_support(
    dept_lookup: Dict[str, str],
    excluded_logs: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Process local Kaggle Customer Support dataset if available, stripping all PII."""
    src_dir = RAW_DIR / "customer_support"
    files = [
        p for p in sorted(src_dir.iterdir())
        if p.is_file() and p.suffix.lower() in (".csv", ".xlsx", ".xls", ".parquet")
    ]
    if not files:
        print("  [INFO] customer_support not present locally; skipping (manual download required).")
        return []

    records: List[Dict[str, Any]] = []
    for file_path in files:
        if file_path.suffix.lower() == ".csv":
            df = pd.read_csv(file_path)
        elif file_path.suffix.lower() in (".xlsx", ".xls"):
            df = pd.read_excel(file_path)
        else:
            df = pd.read_parquet(file_path)

        for idx, row in df.iterrows():
            ticket_id = str(row.get("Ticket ID", f"cs_{idx}"))
            ticket_type = str(row.get("Ticket Type", "UNKNOWN")).strip()
            subject = str(row.get("Ticket Subject", "")).strip()
            desc = str(row.get("Ticket Description", "")).strip()
            combined_raw = f"{subject}. {desc}".strip(". ") if subject else desc
            cleaned, is_valid, rej_reason = clean_text(combined_raw)
            if not is_valid:
                excluded_logs.append(
                    {
                        "source": "customer_support",
                        "source_split": "full",
                        "source_id": ticket_id,
                        "original_category": ticket_type,
                        "exclusion_reason": f"text_cleaning_rejected:{rej_reason}",
                        "original_text_preview": combined_raw[:120],
                    }
                )
                continue

            lower = cleaned.lower()
            if any(
                kw in lower
                for kw in ("{product_purchased}", "warranty", "shipping", "delivery", "tv", "laptop", "camera", "xbox", "playstation", "printer")
            ):
                excluded_logs.append(
                    {
                        "source": "customer_support",
                        "source_split": "full",
                        "source_id": ticket_id,
                        "original_category": ticket_type,
                        "exclusion_reason": "retail_consumer_product_irrelevant",
                        "original_text_preview": cleaned[:120],
                    }
                )
                continue

            if "billing" in ticket_type.lower() or "payment" in lower:
                cat = "ACCOUNTS"
                rev = "pending_license_and_domain_review"
            elif any(kw in lower for kw in ("login", "password", "portal", "system error", "application")):
                cat = "NEEDS_CLARIFICATION"
                rev = "pending_license_and_domain_review"
            else:
                excluded_logs.append(
                    {
                        "source": "customer_support",
                        "source_split": "full",
                        "source_id": ticket_id,
                        "original_category": ticket_type,
                        "exclusion_reason": "unrelated_customer_support_ticket",
                        "original_text_preview": cleaned[:120],
                    }
                )
                continue

            records.append(
                {
                    "record_id": f"cs_{ticket_id}",
                    "text": cleaned,
                    "category": cat,
                    "department": dept_lookup.get(cat, "NONE"),
                    "severity": str(row.get("Ticket Priority", "UNKNOWN")).strip() or "UNKNOWN",
                    "source": "customer_support",
                    "source_id": ticket_id,
                    "original_category": ticket_type,
                    "original_department": "UNKNOWN",
                    "is_synthetic": False,
                    "review_status": rev,
                    "concern_count": 1,
                    "group_id": f"cs_row_{ticket_id}",
                    "license_status": "pending_kaggle_license_verification",
                    "original_text": combined_raw,
                    "source_split": "full",
                    "mapping_note": "Local customer_support ticket mapped conservatively; verify Kaggle license before redistribution.",
                    "detected_concerns": cat,
                }
            )
    return records


def run_mapping() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run conservative mapping across all external sources and save audit/filter logs."""
    dept_lookup = load_department_lookup()
    excluded_logs: List[Dict[str, Any]] = []

    print("\n[MAP] Mapping university_complaints...")
    uc_train, uc_official_test = process_university_complaints(dept_lookup, excluded_logs)
    print(f"  -> university_complaints train mapped: {len(uc_train)}, official test mapped: {len(uc_official_test)}")

    print("[MAP] Checking student_help...")
    sh_records = process_student_help(excluded_logs)
    print(f"  -> student_help included: {len(sh_records)} (excluded due to unclear license)")

    print("[MAP] Selectively mapping banking77...")
    b77_records, b77_filter_df = process_banking77(dept_lookup, excluded_logs)
    print(f"  -> banking77 supplementary included: {len(b77_records)}")

    print("[MAP] Checking customer_support...")
    cs_records = process_customer_support(dept_lookup, excluded_logs)
    print(f"  -> customer_support included: {len(cs_records)}")

    external_df = pd.DataFrame(uc_train + b77_records + cs_records, columns=UNIFIED_COLUMNS)
    official_test_df = pd.DataFrame(uc_official_test, columns=UNIFIED_COLUMNS)
    excluded_df = pd.DataFrame(
        excluded_logs,
        columns=["source", "source_split", "source_id", "original_category", "exclusion_reason", "original_text_preview"],
    )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    excluded_df.to_csv(REPORTS_DIR / "excluded_records_log.csv", index=False, encoding="utf-8")
    b77_filter_df.to_csv(REPORTS_DIR / "banking77_filter_report.csv", index=False, encoding="utf-8")
    print(f"[MAP] Exclusion log saved ({len(excluded_df)} records) -> dataset/reports/excluded_records_log.csv")
    print("[MAP] Banking77 filter report saved -> dataset/reports/banking77_filter_report.csv")

    return external_df, official_test_df, excluded_df


if __name__ == "__main__":
    run_mapping()
