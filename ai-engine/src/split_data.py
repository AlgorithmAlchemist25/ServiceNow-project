"""Group-aware stratified data splitting, manual review application, and leakage verification.

Produces:
- dataset/processed/train.csv
- dataset/processed/validation.csv
- dataset/processed/test.csv
- dataset/processed/official_source_test.csv (preserved unchanged)
- dataset/processed/official_source_test_reviewed.csv (annotated copy with manual review decisions)
- dataset/processed/multi_concern.csv
- dataset/processed/unclear_examples.csv
- dataset/processed/uniguide_dataset.csv
- dataset/reports/category_distribution.csv
- dataset/reports/final_category_distribution.csv
- dataset/reports/final_source_distribution.csv
- dataset/reports/manual_review_application_report.csv
- dataset/reports/split_leakage_report.md
- dataset/reports/evaluation_plan.md
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import StratifiedShuffleSplit

from detect_duplicates import (
    CHAR_SIM_THRESHOLD,
    COMBINED_CHAR_FLOOR,
    WORD_JACCARD_THRESHOLD,
    _jaccard,
    _word_tokens,
    strip_boilerplate_for_comparison,
)

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = AI_ENGINE_ROOT / "dataset" / "processed"
REPORTS_DIR = AI_ENGINE_ROOT / "dataset" / "reports"

RANDOM_SEED = 42
ELIGIBLE_CATEGORIES = {
    "ACADEMIC ADVISING",
    "LEARNING SUPPORT",
    "FINANCIAL AID",
    "ACCOUNTS",
    "EXAMINATION",
    "ADMINISTRATION",
    "HOSTEL SUPPORT",
    "TRANSPORT",
    "WELLBEING SUPPORT",
}
UNCLEAR_STATES = {"NEEDS_CLARIFICATION", "UNKNOWN", "OUT_OF_SCOPE"}
MIN_RELIABLE_EXAMPLES_PER_CATEGORY = 10


def _load_manual_review_decisions() -> Dict[str, Dict[str, str]]:
    """Load manual review recommendations from processed/ or reports/."""
    processed_path = PROCESSED_DIR / "manual_review_report.csv"
    reports_path = REPORTS_DIR / "manual_review_report.csv"
    src_path = processed_path if processed_path.exists() else reports_path
    if not src_path.exists():
        return {}
    mr_df = pd.read_csv(src_path)
    decisions: Dict[str, Dict[str, str]] = {}
    for _, r in mr_df.iterrows():
        decisions[str(r["record_id"])] = {
            "recommendation": str(r["recommendation"]).strip(),
            "suggested_category": str(r["suggested_category"]).strip(),
            "reason_for_manual_review": str(r["reason_for_manual_review"]).strip(),
        }
    return decisions


def apply_manual_review_decisions(
    pool_df: pd.DataFrame,
    official_test_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Apply manual review decisions to pool_df and create reviewed copy of official_test_df.

    Never modifies the original official_test_df in place.
    Returns (updated_pool_df, reviewed_official_test_df, application_log_df).
    """
    decisions = _load_manual_review_decisions()
    pool_out = pool_df.copy()
    off_reviewed = official_test_df.copy()
    log_rows: List[Dict[str, Any]] = []

    def _apply_to_frame(df: pd.DataFrame, is_official_test: bool) -> pd.DataFrame:
        for idx, r in df.iterrows():
            rid = str(r["record_id"])
            if rid not in decisions:
                continue
            dec = decisions[rid]
            rec = dec["recommendation"]
            prev_cat = str(r["category"])
            prev_rev = str(r["review_status"])

            if rec == "exclude":
                new_cat = "OUT_OF_SCOPE"
                new_dept = "NONE"
                new_rev = "reviewed_manual_excluded_to_oos"
                action = (
                    "Annotated in official_source_test_reviewed.csv as OUT_OF_SCOPE (original official_source_test.csv unchanged)"
                    if is_official_test
                    else "Moved to OUT_OF_SCOPE in unclear_examples.csv (excluded from 9-class training)"
                )
            else:
                new_cat = "NEEDS_CLARIFICATION"
                new_dept = "NONE"
                new_rev = "reviewed_keep_for_clarification"
                action = (
                    "Annotated in official_source_test_reviewed.csv as NEEDS_CLARIFICATION (original official_source_test.csv unchanged)"
                    if is_official_test
                    else "Kept as NEEDS_CLARIFICATION in unclear_examples.csv"
                )

            df.at[idx, "category"] = new_cat
            df.at[idx, "department"] = new_dept
            df.at[idx, "review_status"] = new_rev
            df.at[idx, "detected_concerns"] = new_cat
            df.at[idx, "mapping_note"] = f"{r['mapping_note']} | manual_review={rec}"

            log_rows.append(
                {
                    "record_id": rid,
                    "source_split_group": "official_source_test" if is_official_test else "training_unclear_pool",
                    "original_official_test_preserved": is_official_test,
                    "previous_category": prev_cat,
                    "previous_review_status": prev_rev,
                    "manual_recommendation": rec,
                    "applied_category": new_cat,
                    "applied_review_status": new_rev,
                    "action_taken": action,
                }
            )
        return df

    pool_out = _apply_to_frame(pool_out, is_official_test=False)
    off_reviewed = _apply_to_frame(off_reviewed, is_official_test=True)
    log_df = pd.DataFrame(log_rows)
    return pool_out, off_reviewed, log_df


def _assign_group_splits(
    eligible_df: pd.DataFrame,
    random_seed: int = RANDOM_SEED,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, List[str]]:
    """Split eligible single-concern records into train/val/test by group_id."""
    warnings: List[str] = []
    if eligible_df.empty:
        empty = eligible_df.copy()
        return empty, empty, empty, ["No eligible single-concern records found."]

    group_df = (
        eligible_df.groupby("group_id", sort=True)
        .agg(category=("category", "first"), size=("record_id", "count"))
        .reset_index()
    )

    cat_group_counts = group_df["category"].value_counts()
    cat_record_counts = eligible_df["category"].value_counts()
    for cat in sorted(ELIGIBLE_CATEGORIES):
        rec_cnt = int(cat_record_counts.get(cat, 0))
        grp_cnt = int(cat_group_counts.get(cat, 0))
        if rec_cnt < MIN_RELIABLE_EXAMPLES_PER_CATEGORY or grp_cnt < 3:
            warnings.append(
                f"Category '{cat}' has only {rec_cnt} records across {grp_cnt} groups; "
                "split reliability may be limited."
            )

    rare_cats = set(cat_group_counts[cat_group_counts < 3].index)
    strat_groups = group_df[~group_df["category"].isin(rare_cats)].reset_index(drop=True)
    rare_groups = group_df[group_df["category"].isin(rare_cats)].reset_index(drop=True)

    train_groups = set()
    val_groups = set()
    test_groups = set()

    if len(strat_groups) >= 5 and strat_groups["category"].nunique() >= 1:
        sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.30, random_state=random_seed)
        train_idx, temp_idx = next(sss1.split(strat_groups["group_id"], strat_groups["category"]))
        train_groups.update(strat_groups.iloc[train_idx]["group_id"].tolist())

        temp_df = strat_groups.iloc[temp_idx].reset_index(drop=True)
        temp_counts = temp_df["category"].value_counts()
        temp_rare = set(temp_counts[temp_counts < 2].index)
        temp_strat = temp_df[~temp_df["category"].isin(temp_rare)].reset_index(drop=True)
        temp_single = temp_df[temp_df["category"].isin(temp_rare)].reset_index(drop=True)

        if len(temp_strat) >= 2:
            sss2 = StratifiedShuffleSplit(n_splits=1, test_size=0.50, random_state=random_seed)
            v_idx, t_idx = next(sss2.split(temp_strat["group_id"], temp_strat["category"]))
            val_groups.update(temp_strat.iloc[v_idx]["group_id"].tolist())
            test_groups.update(temp_strat.iloc[t_idx]["group_id"].tolist())

        for i, gid in enumerate(temp_single["group_id"].tolist()):
            if i % 2 == 0:
                test_groups.add(gid)
            else:
                val_groups.add(gid)

    for gid in rare_groups["group_id"].tolist():
        train_groups.add(gid)

    train_df = eligible_df[eligible_df["group_id"].isin(train_groups)].copy().reset_index(drop=True)
    val_df = eligible_df[eligible_df["group_id"].isin(val_groups)].copy().reset_index(drop=True)
    test_df = eligible_df[eligible_df["group_id"].isin(test_groups)].copy().reset_index(drop=True)

    assert train_groups.isdisjoint(val_groups), "Group leakage between train and val!"
    assert train_groups.isdisjoint(test_groups), "Group leakage between train and test!"
    assert val_groups.isdisjoint(test_groups), "Group leakage between val and test!"

    return train_df, val_df, test_df, warnings


def verify_split_leakage(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    official_test_df: pd.DataFrame,
) -> Dict[str, Any]:
    """Independently verify zero group, exact, or near-duplicate leakage across splits."""
    pairs = [
        ("train", train_df, "validation", val_df),
        ("train", train_df, "test", test_df),
        ("validation", val_df, "test", test_df),
        ("train", train_df, "official_source_test", official_test_df),
        ("validation", val_df, "official_source_test", official_test_df),
        ("test", test_df, "official_source_test", official_test_df),
    ]
    results: List[Dict[str, Any]] = []
    any_leak = False

    for name1, df1, name2, df2 in pairs:
        grp_overlap = len(set(df1["group_id"].astype(str)) & set(df2["group_id"].astype(str)))
        comp1 = df1["text"].map(strip_boilerplate_for_comparison).tolist()
        comp2 = df2["text"].map(strip_boilerplate_for_comparison).tolist()
        exact_overlap = len(set(comp1) & set(comp2))

        near_hits = 0
        max_char = 0.0
        if comp1 and comp2:
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
            mat = vec.fit_transform(comp1 + comp2)
            sim = cosine_similarity(mat[: len(comp1)], mat[len(comp1) :])
            max_char = float(sim.max())
            tok1 = [_word_tokens(t) for t in comp1]
            tok2 = [_word_tokens(t) for t in comp2]
            rows_i, cols_j = np.where(sim >= COMBINED_CHAR_FLOOR)
            for i, j in zip(rows_i.tolist(), cols_j.tolist()):
                cs = float(sim[i, j])
                wj = _jaccard(tok1[i], tok2[j])
                if cs >= CHAR_SIM_THRESHOLD or (wj >= WORD_JACCARD_THRESHOLD and cs >= COMBINED_CHAR_FLOOR):
                    near_hits += 1

        if grp_overlap > 0 or exact_overlap > 0 or near_hits > 0:
            any_leak = True
        results.append(
            {
                "split_a": name1,
                "split_b": name2,
                "group_id_overlap": grp_overlap,
                "boilerplate_stripped_exact_overlap": exact_overlap,
                "near_duplicate_hits": near_hits,
                "max_char_similarity": round(max_char, 4),
            }
        )

    report_lines = [
        "# UniGuide Split & Leakage Verification Report",
        "",
        f"- **Character TF-IDF Threshold**: `>= {CHAR_SIM_THRESHOLD}` (after comparison-only boilerplate stripping)",
        f"- **Word Jaccard + Char Floor Threshold**: `word_jaccard >= {WORD_JACCARD_THRESHOLD}` AND `char_sim >= {COMBINED_CHAR_FLOOR}`",
        f"- **Zero Leakage Confirmed**: `{not any_leak}`",
        "",
        "## Cross-Split Audit Table",
        "",
        "| Split A | Split B | `group_id` Overlap | Exact Overlap | Near-Duplicate Hits | Max Char Sim |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for r in results:
        report_lines.append(
            f"| `{r['split_a']}` | `{r['split_b']}` | {r['group_id_overlap']} | "
            f"{r['boilerplate_stripped_exact_overlap']} | {r['near_duplicate_hits']} | {r['max_char_similarity']} |"
        )
    (REPORTS_DIR / "split_leakage_report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    return {"zero_leakage": not any_leak, "pairs": results}


def run_splitting(
    clean_pool_df: pd.DataFrame,
    official_test_df: pd.DataFrame,
    dedup_stats: Dict[str, Any],
) -> Dict[str, Any]:
    """Apply manual review decisions, split eligible rows, verify leakage, and write outputs."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    df_reviewed, official_test_reviewed_df, mr_app_df = apply_manual_review_decisions(clean_pool_df, official_test_df)
    mr_app_df.to_csv(REPORTS_DIR / "manual_review_application_report.csv", index=False, encoding="utf-8")

    # Separate handling states
    multi_mask = (df_reviewed["concern_count"] >= 2) | (df_reviewed["category"] == "MULTI_CONCERN")
    unclear_mask = (~multi_mask) & (
        df_reviewed["category"].isin(UNCLEAR_STATES) | (df_reviewed["review_status"] == "pending_review")
    )
    eligible_mask = (~multi_mask) & (~unclear_mask) & (df_reviewed["category"].isin(ELIGIBLE_CATEGORIES))

    multi_df = df_reviewed[multi_mask].copy().reset_index(drop=True)
    unclear_df = df_reviewed[unclear_mask].copy().reset_index(drop=True)
    eligible_df = df_reviewed[eligible_mask].copy().reset_index(drop=True)

    train_df, val_df, test_df, split_warnings = _assign_group_splits(eligible_df, RANDOM_SEED)

    # Tag dataset_split on combined master table
    split_tag_map: Dict[str, str] = {}
    for rid in train_df["record_id"]:
        split_tag_map[rid] = "train"
    for rid in val_df["record_id"]:
        split_tag_map[rid] = "validation"
    for rid in test_df["record_id"]:
        split_tag_map[rid] = "test"
    for rid in multi_df["record_id"]:
        split_tag_map[rid] = "multi_concern"
    for rid in unclear_df["record_id"]:
        split_tag_map[rid] = "unclear_examples"

    pool_master = df_reviewed.copy()
    pool_master["dataset_split"] = pool_master["record_id"].map(lambda r: split_tag_map.get(r, "unassigned"))

    off_master = official_test_df.copy()
    if not off_master.empty:
        off_master["dataset_split"] = "official_source_test"

    unified_df = pd.concat([pool_master, off_master], ignore_index=True)

    # Write processed CSV files (do NOT overwrite official_source_test.csv if it already matches!)
    unified_df.to_csv(PROCESSED_DIR / "uniguide_dataset.csv", index=False, encoding="utf-8")
    train_df.to_csv(PROCESSED_DIR / "train.csv", index=False, encoding="utf-8")
    val_df.to_csv(PROCESSED_DIR / "validation.csv", index=False, encoding="utf-8")
    test_df.to_csv(PROCESSED_DIR / "test.csv", index=False, encoding="utf-8")

    official_path = PROCESSED_DIR / "official_source_test.csv"
    if not official_path.exists():
        official_test_df.to_csv(official_path, index=False, encoding="utf-8")

    official_test_reviewed_df.to_csv(PROCESSED_DIR / "official_source_test_reviewed.csv", index=False, encoding="utf-8")
    multi_df.to_csv(PROCESSED_DIR / "multi_concern.csv", index=False, encoding="utf-8")
    unclear_df.to_csv(PROCESSED_DIR / "unclear_examples.csv", index=False, encoding="utf-8")

    # Verify cross-split leakage
    leakage_audit = verify_split_leakage(train_df, val_df, test_df, official_test_df)

    # Build category_distribution.csv & final_category_distribution.csv
    dist_rows: List[Dict[str, Any]] = []
    all_cats = sorted(set(unified_df["category"].unique()))
    for cat in all_cats:
        dist_rows.append(
            {
                "category": cat,
                "total_unified": int((unified_df["category"] == cat).sum()),
                "train": int((train_df["category"] == cat).sum()),
                "validation": int((val_df["category"] == cat).sum()),
                "test": int((test_df["category"] == cat).sum()),
                "official_source_test": int((official_test_df["category"] == cat).sum()) if not official_test_df.empty else 0,
                "official_source_test_reviewed": int((official_test_reviewed_df["category"] == cat).sum()) if not official_test_reviewed_df.empty else 0,
                "multi_concern": int((multi_df["category"] == cat).sum()),
                "unclear_examples": int((unclear_df["category"] == cat).sum()),
                "synthetic_count": int(((unified_df["category"] == cat) & (unified_df["is_synthetic"] == True)).sum()),
                "real_or_external_count": int(((unified_df["category"] == cat) & (unified_df["is_synthetic"] == False)).sum()),
            }
        )
    dist_df = pd.DataFrame(dist_rows)
    dist_df.to_csv(REPORTS_DIR / "category_distribution.csv", index=False, encoding="utf-8")
    dist_df.to_csv(REPORTS_DIR / "final_category_distribution.csv", index=False, encoding="utf-8")

    # Build final_source_distribution.csv
    src_rows: List[Dict[str, Any]] = []
    for src in sorted(unified_df["source"].unique()):
        sub = unified_df[unified_df["source"] == src]
        src_rows.append(
            {
                "source": src,
                "total_unified": int(len(sub)),
                "train": int((train_df["source"] == src).sum()),
                "validation": int((val_df["source"] == src).sum()),
                "test": int((test_df["source"] == src).sum()),
                "official_source_test": int((official_test_df["source"] == src).sum()) if not official_test_df.empty else 0,
                "multi_concern": int((multi_df["source"] == src).sum()),
                "unclear_examples": int((unclear_df["source"] == src).sum()),
                "synthetic_count": int((sub["is_synthetic"] == True).sum()),
                "non_synthetic_count": int((sub["is_synthetic"] == False).sum()),
            }
        )
    pd.DataFrame(src_rows).to_csv(REPORTS_DIR / "final_source_distribution.csv", index=False, encoding="utf-8")

    # Update evaluation_plan.md
    plan_lines = [
        "# UniGuide Dataset Splitting & Evaluation Plan (Post-Remediation)",
        "",
        "> [!WARNING]",
        "> The internal `test.csv` split contains authored synthetic UniGuide examples (`is_synthetic = true`) and selective cross-domain `banking77` examples.",
        "> Therefore, `test.csv` is **not** an independent real-world university benchmark and must not be reported as real-world generalization performance.",
        "",
        "## Split Methodology",
        "",
        f"- **Random Seed**: `{RANDOM_SEED}`",
        f"- **Grouping Key**: `group_id` (preserves `Complaint_Group_ID` plus boilerplate-stripped char-ngram >= `{CHAR_SIM_THRESHOLD}` and word-Jaccard >= `{WORD_JACCARD_THRESHOLD}` paraphrase clusters).",
        "- **Splitting Strategy**: Group-aware `StratifiedShuffleSplit` (70% `train.csv` / 15% `validation.csv` / 15% `test.csv`) applied **only** to eligible single-concern records across the 9 UniGuide categories.",
        "- **Official Test Isolation**: `official_source_test.csv` preserves the original `university_complaints` test split unchanged; `official_source_test_reviewed.csv` provides the manually reviewed test annotations.",
        "- **Handling State Separation**: `multi_concern.csv` (`concern_count >= 2`) and `unclear_examples.csv` (`NEEDS_CLARIFICATION`, `OUT_OF_SCOPE`, `UNKNOWN`) are excluded from single-label classification splits.",
        "",
        "## Split Counts",
        "",
        f"- `uniguide_dataset.csv`: **{len(unified_df)}**",
        f"- `train.csv`: **{len(train_df)}**",
        f"- `validation.csv`: **{len(val_df)}**",
        f"- `test.csv`: **{len(test_df)}**",
        f"- `official_source_test.csv` (unchanged): **{len(official_test_df)}**",
        f"- `official_source_test_reviewed.csv`: **{len(official_test_reviewed_df)}**",
        f"- `multi_concern.csv`: **{len(multi_df)}**",
        f"- `unclear_examples.csv`: **{len(unclear_df)}**",
        "",
        "## Duplicate & Leakage Summary",
        "",
        f"- Exact duplicates removed (pool): {dedup_stats.get('exact_duplicates_removed_pool', 0)}",
        f"- Exact duplicates removed (official test): {dedup_stats.get('exact_duplicates_removed_official_test', 0)}",
        f"- Leakage rows removed against official test: {dedup_stats.get('official_test_leakage_removed_from_pool', 0)}",
        f"- Near-duplicate pairs clustered: {dedup_stats.get('near_duplicate_pairs_detected', 0)}",
        f"- Multi-record paraphrase clusters kept intact: {dedup_stats.get('paraphrase_clusters_multi_record', 0)}",
        f"- Cross-split leakage audit zero_leakage: `{leakage_audit['zero_leakage']}`",
        "",
        "## Split & Coverage Warnings",
        "",
    ]
    if split_warnings:
        for w in split_warnings:
            plan_lines.append(f"- {w}")
    else:
        plan_lines.append("- All 9 UniGuide categories meet minimum split size thresholds (`>= 10` records and `>= 3` distinct groups).")

    (REPORTS_DIR / "evaluation_plan.md").write_text("\n".join(plan_lines) + "\n", encoding="utf-8")

    return {
        "unified_total": int(len(unified_df)),
        "train": int(len(train_df)),
        "validation": int(len(val_df)),
        "test": int(len(test_df)),
        "official_source_test": int(len(official_test_df)),
        "official_source_test_reviewed": int(len(official_test_reviewed_df)),
        "multi_concern": int(len(multi_df)),
        "unclear_examples": int(len(unclear_df)),
        "zero_leakage": leakage_audit["zero_leakage"],
        "warnings": split_warnings,
    }
