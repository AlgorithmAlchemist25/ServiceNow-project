"""End-to-end UniGuide AI dataset preparation pipeline.

Executes PII regression tests, download/verification, raw inspection,
conservative label mapping, custom synthetic data generation, boilerplate-aware
duplicate/paraphrase clustering, manual review application, and group-aware
stratified splitting. Does NOT train any ML model.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from clean_data import run_pii_regression_tests
from create_custom_data import run_custom_generation
from detect_duplicates import deduplicate_and_cluster
from download_data import run_download
from inspect_data import run_inspection
from map_labels import run_mapping
from split_data import run_splitting

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = AI_ENGINE_ROOT / "dataset" / "reports"
PROCESSED_DIR = AI_ENGINE_ROOT / "dataset" / "processed"


def run_all(force_download: bool = False, skip_download: bool = False) -> Dict[str, Any]:
    """Run the full dataset preparation pipeline and print validation summary."""
    print("=" * 72)
    print("UNIGUIDE AI DATASET PREPARATION PIPELINE (NO MODEL TRAINING)")
    print("=" * 72)

    pii_results = run_pii_regression_tests()
    print(f"[PII] Regression tests: {pii_results['passed']}/{pii_results['total']} passed")
    if not pii_results["all_passed"]:
        raise RuntimeError("PII regression tests failed! Aborting pipeline.")

    if not skip_download:
        run_download(force=force_download)

    inspections = run_inspection()
    external_df, official_test_df, excluded_df = run_mapping()
    synthetic_df = run_custom_generation()

    # Combine external mapped pool + synthetic records for deduplication & clustering
    combined_pool = pd.concat([external_df, synthetic_df], ignore_index=True)
    clean_pool_df, clean_official_test_df, dup_logs, dedup_stats = deduplicate_and_cluster(
        combined_pool, official_test_df
    )

    if dup_logs:
        dup_df = pd.DataFrame(dup_logs, columns=excluded_df.columns)
        full_excluded_df = pd.concat([excluded_df, dup_df], ignore_index=True)
    else:
        full_excluded_df = excluded_df
    full_excluded_df.to_csv(REPORTS_DIR / "excluded_records_log.csv", index=False, encoding="utf-8")

    split_stats = run_splitting(clean_pool_df, clean_official_test_df, dedup_stats)

    # Compute exact validation summary from generated outputs
    unified_df = pd.read_csv(PROCESSED_DIR / "uniguide_dataset.csv")
    manual_review_count = int((unified_df["review_status"].astype(str).str.contains("pending")).sum())
    total_dup_removed = (
        dedup_stats["exact_duplicates_removed_pool"]
        + dedup_stats["exact_duplicates_removed_official_test"]
        + dedup_stats["official_test_leakage_removed_from_pool"]
    )

    actual_downloaded = {k: int(v.get("actual_records", 0)) for k, v in inspections.items()}
    license_notes = {
        k: v.get("license_and_reuse", {}).get("reuse_status", "unknown")
        for k, v in inspections.items()
    }
    missing_or_errors = {
        k: v.get("download_status")
        for k, v in inspections.items()
        if v.get("actual_records", 0) == 0 or v.get("download_status") != "downloaded"
    }

    summary: Dict[str, Any] = {
        "pii_regression_tests": {
            "total": pii_results["total"],
            "passed": pii_results["passed"],
            "all_passed": pii_results["all_passed"],
        },
        "actual_downloaded_records_per_dataset": actual_downloaded,
        "total_external_records_inspected": sum(actual_downloaded.values()),
        "total_records_excluded": int(len(full_excluded_df)),
        "excluded_by_reason": {str(k): int(v) for k, v in full_excluded_df["exclusion_reason"].value_counts().items()},
        "external_records_mapped_pre_dedup": int(len(external_df) + len(official_test_df)),
        "records_requiring_manual_review_remaining": manual_review_count,
        "duplicate_and_leakage_records_removed": int(total_dup_removed),
        "near_duplicate_pairs_clustered": int(dedup_stats["near_duplicate_pairs_detected"]),
        "paraphrase_clusters_multi_record": int(dedup_stats["paraphrase_clusters_multi_record"]),
        "synthetic_records_in_final_dataset": int((unified_df["is_synthetic"] == True).sum()),
        "final_unified_dataset_size": int(len(unified_df)),
        "splits": split_stats,
        "records_per_uniguide_category": {str(k): int(v) for k, v in unified_df["category"].value_counts().items()},
        "records_per_source": {str(k): int(v) for k, v in unified_df["source"].value_counts().items()},
        "multi_concern_records": int(split_stats["multi_concern"]),
        "unclear_records": int(split_stats["unclear_examples"]),
        "license_restrictions": license_notes,
        "missing_datasets_or_download_errors": missing_or_errors,
    }

    (REPORTS_DIR / "pipeline_validation_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("\n" + "=" * 72)
    print("FINAL VALIDATION SUMMARY (ACTUAL EXECUTION COUNTS)")
    print("=" * 72)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run UniGuide AI dataset preparation pipeline.")
    parser.add_argument("--force-download", action="store_true", help="Force re-downloading Hugging Face datasets.")
    parser.add_argument("--skip-download", action="store_true", help="Skip download step and use existing raw files.")
    args = parser.parse_args()
    run_all(force_download=args.force_download, skip_download=args.skip_download)


if __name__ == "__main__":
    main()
