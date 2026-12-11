"""Exact and near-duplicate / paraphrase detection for the UniGuide dataset.

Remediation enhancements (Issue 3):
- Normalize text and strip common boilerplate suffixes ONLY in the comparison
  representation while preserving original cleaned text in the dataset.
- Combine character n-gram TF-IDF cosine similarity and word-level Jaccard
  similarity to detect paraphrases across differing boilerplate variants.
- Group near-duplicates into shared group_id clusters before data splitting.
- Guard against exact or near-duplicate leakage with official_source_test.
- Write dataset/reports/duplicate_cluster_report.csv.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from clean_data import normalize_for_matching

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = AI_ENGINE_ROOT / "dataset" / "reports"

SOURCE_PRIORITY = {
    "university_complaints": 0,
    "uniguide_synthetic": 1,
    "banking77": 2,
    "customer_support": 3,
}

BOILERPLATE_SUFFIX_RE = re.compile(
    r"(?:\s*\(variation-\d+\)\s*$"
    r"|\s*(?:please look into it\.?|this is affecting regular activities\.?|"
    r"needs attention\.?|kindly verify and take action\.?|"
    r"would appreciate a resolution soon\.?|requesting a quick check\.?)\s*$)",
    re.IGNORECASE,
)

CHAR_SIM_THRESHOLD = 0.72
WORD_JACCARD_THRESHOLD = 0.65
COMBINED_CHAR_FLOOR = 0.58


def strip_boilerplate_for_comparison(text: str) -> str:
    """Normalize text and strip trailing boilerplate phrases for comparison only."""
    s = normalize_for_matching(text)
    # Strip repeatedly in case multiple boilerplate fragments appear
    for _ in range(3):
        updated = BOILERPLATE_SUFFIX_RE.sub("", s).strip()
        if updated == s:
            break
        s = updated
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _word_tokens(comp_text: str) -> Set[str]:
    return {tok for tok in comp_text.split() if tok}


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


class _UnionFind:
    """Disjoint-set structure to merge paraphrase/near-duplicate group IDs."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def deduplicate_and_cluster(
    pool_df: pd.DataFrame,
    official_test_df: pd.DataFrame,
    char_threshold: float = CHAR_SIM_THRESHOLD,
    jaccard_threshold: float = WORD_JACCARD_THRESHOLD,
) -> Tuple[pd.DataFrame, pd.DataFrame, List[Dict[str, Any]], Dict[str, Any]]:
    """Deduplicate pool_df and cluster paraphrases while protecting official_test_df.

    Returns:
        (clean_pool_df, clean_official_test_df, duplicate_exclusion_logs, stats)
    """
    dup_logs: List[Dict[str, Any]] = []
    stats: Dict[str, Any] = {
        "input_pool_records": int(len(pool_df)),
        "input_official_test_records": int(len(official_test_df)),
        "exact_duplicates_removed_pool": 0,
        "exact_duplicates_removed_official_test": 0,
        "official_test_leakage_removed_from_pool": 0,
        "near_duplicate_pairs_detected": 0,
        "paraphrase_clusters_multi_record": 0,
        "char_similarity_threshold": char_threshold,
        "word_jaccard_threshold": jaccard_threshold,
    }

    # 1. Deduplicate exact text inside official_test_df (preserving order)
    off_df = official_test_df.copy().reset_index(drop=True)
    if not off_df.empty:
        off_df["_norm"] = off_df["text"].map(normalize_for_matching)
        keep_mask = ~off_df["_norm"].duplicated(keep="first")
        removed_off = off_df[~keep_mask]
        for _, r in removed_off.iterrows():
            dup_logs.append(
                {
                    "source": r["source"],
                    "source_split": r.get("source_split", "test"),
                    "source_id": r["source_id"],
                    "original_category": r["original_category"],
                    "exclusion_reason": "exact_duplicate_text_in_official_test",
                    "original_text_preview": str(r["text"])[:120],
                }
            )
        stats["exact_duplicates_removed_official_test"] = int((~keep_mask).sum())
        off_df = off_df[keep_mask].drop(columns=["_norm"]).reset_index(drop=True)

    # 2. Deduplicate exact text in pool_df (keep highest priority source)
    df = pool_df.copy().reset_index(drop=True)
    if df.empty:
        return df, off_df, dup_logs, stats

    df["_prio"] = df["source"].map(lambda s: SOURCE_PRIORITY.get(str(s), 99))
    df["_norm"] = df["text"].map(normalize_for_matching)
    df = df.sort_values(by=["_prio", "record_id"], kind="mergesort").reset_index(drop=True)

    keep_mask = ~df["_norm"].duplicated(keep="first")
    removed_pool = df[~keep_mask]
    for _, r in removed_pool.iterrows():
        dup_logs.append(
            {
                "source": r["source"],
                "source_split": r.get("source_split", ""),
                "source_id": r["source_id"],
                "original_category": r["original_category"],
                "exclusion_reason": "exact_duplicate_text",
                "original_text_preview": str(r["text"])[:120],
            }
        )
    stats["exact_duplicates_removed_pool"] = int((~keep_mask).sum())
    df = df[keep_mask].reset_index(drop=True)

    # 3. Guard against exact or near-duplicate leakage with official_test_df
    if not off_df.empty:
        off_norms = set(off_df["text"].map(normalize_for_matching))
        off_groups = set(off_df["group_id"].dropna().astype(str))
        off_comp = off_df["text"].map(strip_boilerplate_for_comparison).tolist()
        pool_comp = df["text"].map(strip_boilerplate_for_comparison).tolist()

        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
        mat = vec.fit_transform(off_comp + pool_comp)
        n_off = len(off_df)
        sim_to_off = cosine_similarity(mat[n_off:], mat[:n_off])

        off_tokens = [_word_tokens(t) for t in off_comp]
        pool_tokens = [_word_tokens(t) for t in pool_comp]

        leak_flags = []
        for idx in range(len(df)):
            if df.loc[idx, "_norm"] in off_norms or str(df.loc[idx, "group_id"]) in off_groups:
                leak_flags.append(True)
                continue
            is_leak = False
            for j in range(n_off):
                cs = float(sim_to_off[idx, j])
                wj = _jaccard(pool_tokens[idx], off_tokens[j])
                if cs >= char_threshold or (wj >= jaccard_threshold and cs >= COMBINED_CHAR_FLOOR):
                    is_leak = True
                    break
            leak_flags.append(is_leak)

        leak_mask = pd.Series(leak_flags, index=df.index)
        leaked = df[leak_mask]
        for _, r in leaked.iterrows():
            dup_logs.append(
                {
                    "source": r["source"],
                    "source_split": r.get("source_split", ""),
                    "source_id": r["source_id"],
                    "original_category": r["original_category"],
                    "exclusion_reason": "duplicate_or_near_duplicate_leakage_with_official_test",
                    "original_text_preview": str(r["text"])[:120],
                }
            )
        stats["official_test_leakage_removed_from_pool"] = int(leak_mask.sum())
        df = df[~leak_mask].reset_index(drop=True)

    df = df.drop(columns=["_prio", "_norm"], errors="ignore").reset_index(drop=True)

    # 4. Detect near-duplicate / paraphrase pairs within pool_df and merge group_id clusters
    cluster_rows: List[Dict[str, Any]] = []
    if len(df) > 1:
        comp_texts = df["text"].map(strip_boilerplate_for_comparison).tolist()
        token_sets = [_word_tokens(t) for t in comp_texts]
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1)
        mat = vec.fit_transform(comp_texts)
        sim = cosine_similarity(mat)
        uf = _UnionFind(len(df))

        # Union records that already share an original group_id
        group_first_idx: Dict[str, int] = {}
        for i, gid in enumerate(df["group_id"].astype(str)):
            if gid in group_first_idx:
                uf.union(group_first_idx[gid], i)
            else:
                group_first_idx[gid] = i

        near_pairs = 0
        # Candidate pairs with char similarity >= COMBINED_CHAR_FLOOR
        rows_i, cols_j = np.where(np.triu(sim, k=1) >= COMBINED_CHAR_FLOOR)
        for i, j in zip(rows_i.tolist(), cols_j.tolist()):
            cs = float(sim[i, j])
            wj = _jaccard(token_sets[i], token_sets[j])
            if cs >= char_threshold or (wj >= jaccard_threshold and cs >= COMBINED_CHAR_FLOOR):
                near_pairs += 1
                uf.union(i, j)

        stats["near_duplicate_pairs_detected"] = near_pairs

        # Assign canonical group_id per connected component
        comp_members: Dict[int, List[int]] = {}
        for i in range(len(df)):
            root = uf.find(i)
            comp_members.setdefault(root, []).append(i)

        multi_clusters = sum(1 for members in comp_members.values() if len(members) > 1)
        stats["paraphrase_clusters_multi_record"] = multi_clusters

        new_group_ids: List[str] = [""] * len(df)
        for root, members in comp_members.items():
            existing_uc = [
                str(df.loc[m, "group_id"])
                for m in members
                if str(df.loc[m, "group_id"]).startswith("uc_grp_")
            ]
            canonical = existing_uc[0] if existing_uc else str(df.loc[members[0], "group_id"])
            for m in members:
                new_group_ids[m] = canonical
            if len(members) > 1:
                cluster_rows.append(
                    {
                        "cluster_group_id": canonical,
                        "member_count": len(members),
                        "categories": " | ".join(sorted({str(df.loc[m, "category"]) for m in members})),
                        "sources": " | ".join(sorted({str(df.loc[m, "source"]) for m in members})),
                        "record_ids": " | ".join(str(df.loc[m, "record_id"]) for m in members),
                        "sample_text": str(df.loc[members[0], "text"])[:140],
                    }
                )
        df["group_id"] = new_group_ids

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        cluster_rows,
        columns=["cluster_group_id", "member_count", "categories", "sources", "record_ids", "sample_text"],
    ).to_csv(REPORTS_DIR / "duplicate_cluster_report.csv", index=False, encoding="utf-8")

    stats["output_pool_records"] = int(len(df))
    stats["output_official_test_records"] = int(len(off_df))
    return df, off_df, dup_logs, stats
