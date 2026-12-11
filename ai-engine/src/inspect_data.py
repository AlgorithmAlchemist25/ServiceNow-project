"""Inspect all raw datasets for UniGuide and generate data quality reports.

Produces:
- dataset/reports/dataset_inspection.json
- dataset/reports/source_summary.csv
- dataset/reports/data_quality_report.md
- dataset/reports/category_distribution_original.csv
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = AI_ENGINE_ROOT / "dataset" / "raw"
MAPPINGS_DIR = AI_ENGINE_ROOT / "dataset" / "mappings"
REPORTS_DIR = AI_ENGINE_ROOT / "dataset" / "reports"

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{4}\b")
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
ID_LIKE_RE = re.compile(r"\b(?:roll\s*no|reg(?:istration)?\s*no|student\s*id|ticket\s*id|aadhaar|pan)\s*[:#-]?\s*[A-Za-z0-9-]{4,}\b", re.IGNORECASE)

PII_COLUMN_KEYWORDS = (
    "name",
    "email",
    "phone",
    "mobile",
    "address",
    "gender",
    "age",
    "dob",
    "ssn",
    "customer",
)

TEXT_COLUMN_CANDIDATES: Dict[str, List[str]] = {
    "university_complaints": ["Complaint_Description", "text", "description"],
    "student_help": ["text", "message", "content"],
    "banking77": ["text", "utterance", "query"],
    "customer_support": ["Ticket Description", "Ticket Subject", "text", "description"],
}

LABEL_COLUMN_CANDIDATES: Dict[str, List[str]] = {
    "university_complaints": ["Category", "Primary_Department", "Responsible_Departments"],
    "student_help": ["label_name", "label", "category"],
    "banking77": ["label_name", "label", "intent"],
    "customer_support": ["Ticket Type", "Ticket Subject", "Product Purchased"],
}


def load_source_mapping() -> Dict[str, Any]:
    """Load source configuration from dataset/mappings/source_mapping.json."""
    with (MAPPINGS_DIR / "source_mapping.json").open("r", encoding="utf-8") as f:
        return json.load(f)["sources"]


def _read_split_files(raw_dir: Path) -> Tuple[pd.DataFrame, List[str], Dict[str, int]]:
    """Load all CSV/Excel/Parquet files in a raw directory, tagging split name."""
    frames: List[pd.DataFrame] = []
    file_names: List[str] = []
    split_counts: Dict[str, int] = {}

    for path in sorted(raw_dir.iterdir()):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix not in (".csv", ".xlsx", ".xls", ".parquet"):
            continue
        if suffix == ".csv":
            df = pd.read_csv(path)
        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(path)
        else:
            df = pd.read_parquet(path)
        split_name = path.stem
        df = df.copy()
        df["_source_split"] = split_name
        frames.append(df)
        file_names.append(path.name)
        split_counts[split_name] = int(len(df))

    if not frames:
        return pd.DataFrame(), file_names, split_counts

    combined = pd.concat(frames, ignore_index=True)
    return combined, file_names, split_counts


def _pick_column(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    """Return the first matching column name from candidates (case-insensitive fallback)."""
    for col in candidates:
        if col in df.columns:
            return col
    lower_map = {c.lower(): c for c in df.columns}
    for col in candidates:
        if col.lower() in lower_map:
            return lower_map[col.lower()]
    return None


def _normalize_for_dup(text: str) -> str:
    """Normalize text lightly for duplicate detection."""
    cleaned = re.sub(r"\s+", " ", str(text).strip().lower())
    return cleaned


def _compute_text_stats(series: pd.Series) -> Dict[str, Any]:
    """Compute character and word length summary statistics."""
    non_empty = series.dropna().astype(str)
    non_empty = non_empty[non_empty.str.strip() != ""]
    if non_empty.empty:
        return {"count": 0, "char_len": {}, "word_count": {}}
    char_lens = non_empty.str.len()
    word_counts = non_empty.str.split().str.len()
    return {
        "count": int(len(non_empty)),
        "char_len": {
            "min": int(char_lens.min()),
            "median": float(char_lens.median()),
            "mean": round(float(char_lens.mean()), 2),
            "p95": float(np.percentile(char_lens, 95)),
            "max": int(char_lens.max()),
        },
        "word_count": {
            "min": int(word_counts.min()),
            "median": float(word_counts.median()),
            "mean": round(float(word_counts.mean()), 2),
            "p95": float(np.percentile(word_counts, 95)),
            "max": int(word_counts.max()),
        },
    }


def _scan_pii(df: pd.DataFrame, text_col: Optional[str]) -> Dict[str, Any]:
    """Scan columns and text values for potential personal information."""
    pii_columns = [
        c for c in df.columns
        if not c.startswith("_") and any(kw in c.lower() for kw in PII_COLUMN_KEYWORDS)
    ]
    email_hits = 0
    phone_hits = 0
    url_hits = 0
    id_hits = 0
    if text_col and text_col in df.columns:
        texts = df[text_col].dropna().astype(str)
        email_hits = int(texts.str.contains(EMAIL_RE).sum())
        phone_hits = int(texts.str.contains(PHONE_RE).sum())
        url_hits = int(texts.str.contains(URL_RE).sum())
        id_hits = int(texts.str.contains(ID_LIKE_RE).sum())

    return {
        "potential_pii_columns": pii_columns,
        "text_email_matches": email_hits,
        "text_phone_matches": phone_hits,
        "text_url_matches": url_hits,
        "text_id_pattern_matches": id_hits,
    }


def _assess_license(source_key: str, source_cfg: Dict[str, Any], download_meta: Dict[str, Any]) -> Dict[str, Any]:
    """Determine license and reuse status from download metadata and source config."""
    hf_meta = download_meta.get("hf_metadata", {})
    card_license = hf_meta.get("card_license")
    readme = hf_meta.get("readme_snippet") or ""

    if source_key == "university_complaints":
        return {
            "reported_license": source_cfg.get("reported_license"),
            "detected_card_license": card_license,
            "reuse_status": "approved_cc_by_4_0_with_attribution",
            "notes": "CC BY 4.0 permits reuse with attribution; preserve original splits and group IDs.",
        }
    if source_key == "student_help":
        has_clear_license = bool(card_license) and str(card_license).lower() not in ("unknown", "none", "other")
        return {
            "reported_license": source_cfg.get("reported_license"),
            "detected_card_license": card_license,
            "reuse_status": "approved_with_attribution" if has_clear_license else "restricted_unclear_license_inspection_only",
            "notes": (
                f"Detected card license: {card_license}. "
                if has_clear_license
                else "No clear open reuse license detected in dataset card; keep raw inspection separate and do not silently redistribute."
            )
            + (f" README snippet length: {len(readme)} chars." if readme else " No README card text available."),
        }
    if source_key == "banking77":
        return {
            "reported_license": source_cfg.get("reported_license"),
            "detected_card_license": card_license,
            "reuse_status": "approved_cc_by_4_0_with_attribution_selective_domain",
            "notes": "CC BY 4.0 permits reuse with attribution; use only financial-service language patterns relevant to university support.",
        }
    # customer_support
    return {
        "reported_license": source_cfg.get("reported_license"),
        "detected_card_license": None,
        "reuse_status": "pending_kaggle_license_verification",
        "notes": "Kaggle availability does not imply unrestricted redistribution; verify dataset license on Kaggle before redistributing.",
    }


def _detect_irrelevant_and_paraphrases(
    source_key: str,
    df: pd.DataFrame,
    text_col: Optional[str],
    label_col: Optional[str],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Inspect potential irrelevant records and paraphrase/duplicate groups."""
    irrelevant_info: Dict[str, Any] = {"estimated_count": 0, "notes": ""}
    paraphrase_info: Dict[str, Any] = {"group_column": None, "unique_groups": 0, "multi_record_groups": 0, "cross_split_groups": 0}

    if df.empty:
        return irrelevant_info, paraphrase_info

    if source_key == "banking77" and label_col and label_col in df.columns:
        relevant_banking_intents = {
            "pending_transfer",
            "failed_transfer",
            "transfer_not_received_by_recipient",
            "balance_not_updated_after_bank_transfer",
            "balance_not_updated_after_cheque_or_cash_deposit",
            "Refund_not_showing_up",
            "request_refund",
            "extra_charge_on_statement",
            "declined_transfer",
            "transfer_timing",
        }
        labels = df[label_col].astype(str)
        irrel_mask = ~labels.isin(relevant_banking_intents)
        irrelevant_info = {
            "estimated_count": int(irrel_mask.sum()),
            "notes": "Banking-specific card/PIN/ATM/KYC/exchange intents outside university finance patterns.",
        }
    elif source_key == "student_help" and label_col and label_col in df.columns:
        labels = df[label_col].astype(str)
        irrelevant_info = {
            "estimated_count": int((labels == "technical_issue").sum()),
            "notes": "Collaborative learning environment data; technical_issue and non-university collaboration queries may be out of scope.",
        }
    elif source_key == "university_complaints" and "Category" in df.columns:
        irrelevant_info = {
            "estimated_count": int(df["Category"].astype(str).str.lower().isin(["technical"]).sum()),
            "notes": "University Technical complaints require text review (no separate IT category in UniGuide 9-category scope).",
        }
    elif source_key == "customer_support":
        irrelevant_info = {
            "estimated_count": 0,
            "notes": "Requires text-level filtering to exclude consumer product/retail returns and keep portal/login/billing patterns.",
        }

    # Paraphrase groups
    if "Complaint_Group_ID" in df.columns:
        grp = df["Complaint_Group_ID"].dropna()
        grp_counts = grp.value_counts()
        cross_split = 0
        if "_source_split" in df.columns:
            split_per_grp = df.dropna(subset=["Complaint_Group_ID"]).groupby("Complaint_Group_ID")["_source_split"].nunique()
            cross_split = int((split_per_grp > 1).sum())
        paraphrase_info = {
            "group_column": "Complaint_Group_ID",
            "unique_groups": int(grp.nunique()),
            "multi_record_groups": int((grp_counts > 1).sum()),
            "cross_split_groups": cross_split,
        }
    elif text_col and text_col in df.columns:
        # Basic normalized prefix/token overlap indicator
        norm = df[text_col].dropna().astype(str).map(_normalize_for_dup)
        dup_norm = int(norm.duplicated().sum())
        paraphrase_info = {
            "group_column": None,
            "unique_groups": int(norm.nunique()),
            "multi_record_groups": dup_norm,
            "cross_split_groups": 0,
        }

    return irrelevant_info, paraphrase_info


def inspect_single_source(
    source_key: str,
    source_cfg: Dict[str, Any],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Inspect a single raw dataset source and return inspection dict + label rows."""
    raw_dir = AI_ENGINE_ROOT / source_cfg["raw_dir"]
    meta_path = raw_dir / "download_metadata.json"
    download_meta: Dict[str, Any] = {}
    if meta_path.exists():
        try:
            download_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            download_meta = {}

    df, files, split_counts = _read_split_files(raw_dir)
    license_info = _assess_license(source_key, source_cfg, download_meta)

    inspection: Dict[str, Any] = {
        "source_key": source_key,
        "dataset_name": source_cfg["display_name"],
        "original_url": source_cfg["url"],
        "identifier": source_cfg["identifier"],
        "downloaded_files": files,
        "download_status": download_meta.get("status", "available" if not df.empty else "missing"),
        "license_and_reuse": license_info,
        "reported_records": source_cfg.get("reported_records"),
        "actual_records": int(len(df)),
        "split_counts": split_counts,
        "columns": [],
        "dtypes": {},
        "missing_values": {},
        "duplicate_full_rows": 0,
        "duplicate_text_records": 0,
        "empty_text_records": 0,
        "text_column": None,
        "label_column": None,
        "unique_original_labels": [],
        "label_distribution": {},
        "text_length_stats": {},
        "example_records": [],
        "potential_pii": {},
        "potential_irrelevant_records": {},
        "potential_paraphrase_groups": {},
    }

    label_rows: List[Dict[str, Any]] = []
    if df.empty:
        return inspection, label_rows

    user_cols = [c for c in df.columns if not c.startswith("_")]
    text_col = _pick_column(df, TEXT_COLUMN_CANDIDATES.get(source_key, ["text"]))
    label_col = _pick_column(df, LABEL_COLUMN_CANDIDATES.get(source_key, ["label", "Category"]))

    inspection["columns"] = user_cols
    inspection["dtypes"] = {c: str(df[c].dtype) for c in user_cols}
    inspection["missing_values"] = {c: int(df[c].isna().sum()) for c in user_cols}
    inspection["duplicate_full_rows"] = int(df[user_cols].duplicated().sum())
    inspection["text_column"] = text_col
    inspection["label_column"] = label_col

    if text_col:
        text_series = df[text_col]
        empty_mask = text_series.isna() | (text_series.astype(str).str.strip() == "")
        inspection["empty_text_records"] = int(empty_mask.sum())
        non_empty_norm = text_series[~empty_mask].astype(str).map(_normalize_for_dup)
        inspection["duplicate_text_records"] = int(non_empty_norm.duplicated().sum())
        inspection["text_length_stats"] = _compute_text_stats(text_series)

    if label_col:
        label_series = df[label_col].fillna("MISSING").astype(str)
        dist = label_series.value_counts().to_dict()
        inspection["unique_original_labels"] = sorted(dist.keys())
        inspection["label_distribution"] = {str(k): int(v) for k, v in dist.items()}
        total = max(len(df), 1)
        for lbl, cnt in dist.items():
            label_rows.append(
                {
                    "source": source_key,
                    "label_column": label_col,
                    "original_label": str(lbl),
                    "count": int(cnt),
                    "percentage": round((int(cnt) / total) * 100.0, 2),
                }
            )

    # Safe example records (strip obvious PII-named columns from preview)
    safe_cols = [
        c for c in user_cols
        if not any(kw in c.lower() for kw in ("name", "email", "phone", "mobile", "address"))
    ]
    sample_df = df[safe_cols].head(3).fillna("")
    examples = []
    for rec in sample_df.to_dict(orient="records"):
        cleaned_rec = {
            k: (str(v)[:200] + "..." if len(str(v)) > 200 else v)
            for k, v in rec.items()
        }
        examples.append(cleaned_rec)
    inspection["example_records"] = examples

    inspection["potential_pii"] = _scan_pii(df, text_col)
    irrel, para = _detect_irrelevant_and_paraphrases(source_key, df, text_col, label_col)
    inspection["potential_irrelevant_records"] = irrel
    inspection["potential_paraphrase_groups"] = para

    return inspection, label_rows


def write_reports(inspections: Dict[str, Any], label_rows: List[Dict[str, Any]]) -> None:
    """Write dataset_inspection.json, source_summary.csv, category_distribution_original.csv, and data_quality_report.md."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. dataset_inspection.json
    json_path = REPORTS_DIR / "dataset_inspection.json"
    json_path.write_text(json.dumps(inspections, indent=2, ensure_ascii=False), encoding="utf-8")

    # 2. source_summary.csv
    summary_rows = []
    for key, info in inspections.items():
        summary_rows.append(
            {
                "source_key": key,
                "dataset_name": info["dataset_name"],
                "url": info["original_url"],
                "download_status": info["download_status"],
                "files": ", ".join(info["downloaded_files"]) if info["downloaded_files"] else "NONE",
                "reported_records": info["reported_records"],
                "actual_records": info["actual_records"],
                "splits": json.dumps(info["split_counts"]),
                "duplicate_text_records": info["duplicate_text_records"],
                "empty_text_records": info["empty_text_records"],
                "unique_labels": len(info["unique_original_labels"]),
                "license_reported": info["license_and_reuse"]["reported_license"],
                "license_detected": info["license_and_reuse"]["detected_card_license"],
                "reuse_status": info["license_and_reuse"]["reuse_status"],
            }
        )
    pd.DataFrame(summary_rows).to_csv(REPORTS_DIR / "source_summary.csv", index=False, encoding="utf-8")

    # 3. category_distribution_original.csv
    dist_df = pd.DataFrame(
        label_rows,
        columns=["source", "label_column", "original_label", "count", "percentage"],
    )
    dist_df.to_csv(REPORTS_DIR / "category_distribution_original.csv", index=False, encoding="utf-8")

    # 4. data_quality_report.md
    lines = [
        "# UniGuide Raw Dataset Inspection & Data Quality Report",
        "",
        "This report summarizes actual downloaded counts, schemas, missing values, duplicates, PII scans, paraphrase group checks, and licence verification across all four configured sources.",
        "",
        "## Source Overview",
        "",
        "| Source Key | Dataset Name | Status | Reported | Actual | Splits | Empty Text | Text Duplicates | Reuse Status |",
        "|---|---|---|---:|---:|---|---:|---:|---|",
    ]
    for key, info in inspections.items():
        lines.append(
            f"| `{key}` | {info['dataset_name']} | `{info['download_status']}` | "
            f"{info['reported_records']} | {info['actual_records']} | `{json.dumps(info['split_counts'])}` | "
            f"{info['empty_text_records']} | {info['duplicate_text_records']} | `{info['license_and_reuse']['reuse_status']}` |"
        )

    for key, info in inspections.items():
        lines.extend(
            [
                "",
                f"## {info['dataset_name']} (`{key}`)",
                "",
                f"- **URL**: {info['original_url']}",
                f"- **Identifier**: `{info['identifier']}`",
                f"- **Files**: {', '.join(info['downloaded_files']) if info['downloaded_files'] else 'None (not present locally)'}",
                f"- **Licence (Reported / Detected)**: {info['license_and_reuse']['reported_license']} / {info['license_and_reuse']['detected_card_license']}",
                f"- **Reuse Decision**: `{info['license_and_reuse']['reuse_status']}` — {info['license_and_reuse']['notes']}",
                f"- **Actual Records**: {info['actual_records']} (Reported: {info['reported_records']})",
            ]
        )
        if info["actual_records"] == 0:
            lines.append("- **Action Required**: Dataset is unavailable locally. No records were fabricated or substituted.")
            continue
        lines.extend(
            [
                f"- **Columns ({len(info['columns'])})**: {', '.join(info['columns'])}",
                f"- **Missing Values**: `{json.dumps(info['missing_values'])}`",
                f"- **Full Row Duplicates**: {info['duplicate_full_rows']} | **Normalized Text Duplicates**: {info['duplicate_text_records']} | **Empty Texts**: {info['empty_text_records']}",
                f"- **Text Length Stats**: `{json.dumps(info['text_length_stats'])}`",
                f"- **PII Scan**: `{json.dumps(info['potential_pii'])}`",
                f"- **Paraphrase Groups**: `{json.dumps(info['potential_paraphrase_groups'])}`",
                f"- **Potential Irrelevant Records**: `{json.dumps(info['potential_irrelevant_records'])}`",
                f"- **Unique Labels ({len(info['unique_original_labels'])})**: {', '.join(info['unique_original_labels'][:20])}{' ...' if len(info['unique_original_labels']) > 20 else ''}",
            ]
        )

    (REPORTS_DIR / "data_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_inspection() -> Dict[str, Any]:
    """Inspect all configured raw datasets and write inspection reports."""
    sources = load_source_mapping()
    inspections: Dict[str, Any] = {}
    all_label_rows: List[Dict[str, Any]] = []

    for key in ("university_complaints", "student_help", "banking77", "customer_support"):
        print(f"[INSPECT] Inspecting source: {key}")
        insp, lbl_rows = inspect_single_source(key, sources[key])
        inspections[key] = insp
        all_label_rows.extend(lbl_rows)
        print(f"  -> Actual records: {insp['actual_records']}, license status: {insp['license_and_reuse']['reuse_status']}")

    write_reports(inspections, all_label_rows)
    print(f"\n[INSPECT] Reports saved to {REPORTS_DIR.relative_to(AI_ENGINE_ROOT)}")
    return inspections


if __name__ == "__main__":
    run_inspection()
