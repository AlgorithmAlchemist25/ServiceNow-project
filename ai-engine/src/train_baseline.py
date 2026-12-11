"""Train and evaluate the first UniGuide baseline classifier (TF-IDF + Logistic Regression).

Strict rules enforced:
- Uses ONLY train.csv for fitting, validation.csv for model selection, and test.csv
  for final internal evaluation.
- Does NOT use unclear_examples.csv, multi_concern.csv, or official_source_test.csv
  for training, tuning, or threshold selection.
- Saves fitted artifacts to models/ and evaluation reports to reports/.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = AI_ENGINE_ROOT / "dataset" / "processed"
MAPPINGS_DIR = AI_ENGINE_ROOT / "dataset" / "mappings"
MODELS_DIR = AI_ENGINE_ROOT / "models"
REPORTS_DIR = AI_ENGINE_ROOT / "reports"

RANDOM_SEED = 42
APPROVED_CATEGORIES = [
    "ACADEMIC ADVISING",
    "ACCOUNTS",
    "ADMINISTRATION",
    "EXAMINATION",
    "FINANCIAL AID",
    "HOSTEL SUPPORT",
    "LEARNING SUPPORT",
    "TRANSPORT",
    "WELLBEING SUPPORT",
]


def load_department_mapping() -> Dict[str, Any]:
    """Load category-to-department mapping from dataset/mappings/department_mapping.json."""
    with (MAPPINGS_DIR / "department_mapping.json").open("r", encoding="utf-8") as f:
        return json.load(f)


def load_and_verify_splits() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load train, validation, test, and read-only official_source_test splits with integrity checks."""
    train_df = pd.read_csv(PROCESSED_DIR / "train.csv")
    val_df = pd.read_csv(PROCESSED_DIR / "validation.csv")
    test_df = pd.read_csv(PROCESSED_DIR / "test.csv")
    official_test_df = pd.read_csv(PROCESSED_DIR / "official_source_test.csv")

    allowed = set(APPROVED_CATEGORIES)
    for name, df in (("train", train_df), ("validation", val_df), ("test", test_df)):
        cats = set(df["category"].unique())
        unexpected = cats - allowed
        if unexpected:
            raise ValueError(f"Split '{name}' contains non-single-concern/unapproved categories: {unexpected}")
        if (df["concern_count"] != 1).any():
            raise ValueError(f"Split '{name}' contains concern_count != 1 rows!")

    # Verify zero group_id or record_id overlap
    tr_g, va_g, te_g = set(train_df["group_id"]), set(val_df["group_id"]), set(test_df["group_id"])
    ot_g = set(official_test_df["group_id"])
    assert tr_g.isdisjoint(va_g), "Group overlap between train and validation!"
    assert tr_g.isdisjoint(te_g), "Group overlap between train and test!"
    assert va_g.isdisjoint(te_g), "Group overlap between validation and test!"
    assert tr_g.isdisjoint(ot_g), "Group overlap between train and official_source_test!"

    return train_df, val_df, test_df, official_test_df


def select_best_model(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
) -> Tuple[TfidfVectorizer, LogisticRegression, Dict[str, Any], List[Dict[str, Any]]]:
    """Select TF-IDF + Logistic Regression hyperparameters strictly using validation.csv."""
    X_train = train_df["text"].astype(str).tolist()
    y_train = train_df["category"].astype(str).tolist()
    X_val = val_df["text"].astype(str).tolist()
    y_val = val_df["category"].astype(str).tolist()

    candidates = []
    for ngram_range in [(1, 1), (1, 2)]:
        for sublinear_tf in [False, True]:
            for min_df in [1, 2]:
                vec = TfidfVectorizer(
                    lowercase=True,
                    ngram_range=ngram_range,
                    min_df=min_df,
                    sublinear_tf=sublinear_tf,
                    strip_accents="unicode",
                )
                X_tr_vec = vec.fit_transform(X_train)
                X_va_vec = vec.transform(X_val)

                for c_val in [0.5, 1.0, 2.0, 5.0, 10.0]:
                    for cw in [None, "balanced"]:
                        clf = LogisticRegression(
                            C=c_val,
                            class_weight=cw,
                            max_iter=2000,
                            random_state=RANDOM_SEED,
                        )
                        clf.fit(X_tr_vec, y_train)
                        val_pred = clf.predict(X_va_vec)
                        val_acc = float(accuracy_score(y_val, val_pred))
                        _, _, val_macro_f1, _ = precision_recall_fscore_support(
                            y_val, val_pred, average="macro", zero_division=0
                        )
                        _, _, val_weighted_f1, _ = precision_recall_fscore_support(
                            y_val, val_pred, average="weighted", zero_division=0
                        )
                        candidates.append(
                            {
                                "ngram_range": list(ngram_range),
                                "sublinear_tf": sublinear_tf,
                                "min_df": min_df,
                                "C": c_val,
                                "class_weight": cw if cw is not None else "none",
                                "vocab_size": int(len(vec.vocabulary_)),
                                "val_accuracy": round(val_acc, 4),
                                "val_macro_f1": round(float(val_macro_f1), 4),
                                "val_weighted_f1": round(float(val_weighted_f1), 4),
                            }
                        )

    # Sort strictly by validation Macro F1, then validation Accuracy, then smaller C
    candidates_sorted = sorted(
        candidates,
        key=lambda d: (-d["val_macro_f1"], -d["val_accuracy"], d["C"]),
    )
    best_cfg = candidates_sorted[0]

    best_vec = TfidfVectorizer(
        lowercase=True,
        ngram_range=tuple(best_cfg["ngram_range"]),
        min_df=best_cfg["min_df"],
        sublinear_tf=best_cfg["sublinear_tf"],
        strip_accents="unicode",
    )
    X_tr_best = best_vec.fit_transform(X_train)
    best_clf = LogisticRegression(
        C=best_cfg["C"],
        class_weight=None if best_cfg["class_weight"] == "none" else best_cfg["class_weight"],
        max_iter=2000,
        random_state=RANDOM_SEED,
    )
    best_clf.fit(X_tr_best, y_train)
    return best_vec, best_clf, best_cfg, candidates_sorted


def compute_split_metrics(
    vec: TfidfVectorizer,
    clf: LogisticRegression,
    df: pd.DataFrame,
    labels: List[str],
) -> Dict[str, Any]:
    """Compute Accuracy, Precision, Recall, Macro/Weighted F1, per-class report, and confusion matrix."""
    X_vec = vec.transform(df["text"].astype(str).tolist())
    y_true = df["category"].astype(str).tolist()
    y_pred = clf.predict(X_vec).tolist()

    acc = float(accuracy_score(y_true, y_pred))
    p_macro, r_macro, f1_macro, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="macro", zero_division=0
    )
    p_weight, r_weight, f1_weight, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="weighted", zero_division=0
    )

    rep_dict = classification_report(
        y_true, y_pred, labels=labels, output_dict=True, zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=labels)

    return {
        "accuracy": round(acc, 4),
        "macro_precision": round(float(p_macro), 4),
        "macro_recall": round(float(r_macro), 4),
        "macro_f1": round(float(f1_macro), 4),
        "weighted_precision": round(float(p_weight), 4),
        "weighted_recall": round(float(r_weight), 4),
        "weighted_f1": round(float(f1_weight), 4),
        "classification_report": rep_dict,
        "confusion_matrix": cm,
        "y_true": y_true,
        "y_pred": y_pred,
    }


def train_and_evaluate() -> Dict[str, Any]:
    """Run baseline training, validation selection, test evaluation, and save artifacts/reports."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    train_df, val_df, test_df, official_test_df = load_and_verify_splits()
    print(f"[TRAIN] Loaded splits -> train={len(train_df)}, val={len(val_df)}, test={len(test_df)}")

    best_vec, best_clf, best_cfg, all_candidates = select_best_model(train_df, val_df)
    print(f"[TUNE] Best config on validation.csv: {best_cfg}")

    val_metrics = compute_split_metrics(best_vec, best_clf, val_df, APPROVED_CATEGORIES)
    test_metrics = compute_split_metrics(best_vec, best_clf, test_df, APPROVED_CATEGORIES)

    # Read-only diagnostic check on the 11 in-scope real rows of official_source_test.csv (no tuning!)
    in_scope_off = official_test_df[official_test_df["category"].isin(APPROVED_CATEGORIES)].copy()
    off_in_scope_eval: Dict[str, Any] = {"count": int(len(in_scope_off))}
    if not in_scope_off.empty:
        X_off = best_vec.transform(in_scope_off["text"].astype(str).tolist())
        y_off_true = in_scope_off["category"].astype(str).tolist()
        y_off_pred = best_clf.predict(X_off).tolist()
        off_in_scope_eval["accuracy"] = round(float(accuracy_score(y_off_true, y_off_pred)), 4)
        off_in_scope_eval["per_row"] = [
            {
                "record_id": str(r["record_id"]),
                "true": str(r["category"]),
                "pred": str(p),
                "text": str(r["text"]),
            }
            for (_, r), p in zip(in_scope_off.iterrows(), y_off_pred)
        ]

    # Save joblib artifacts
    vec_path = MODELS_DIR / "tfidf_vectorizer.joblib"
    clf_path = MODELS_DIR / "logistic_regression.joblib"
    joblib.dump(best_vec, vec_path)
    joblib.dump(best_clf, clf_path)
    print(f"[SAVE] Saved {vec_path.relative_to(AI_ENGINE_ROOT)} and {clf_path.relative_to(AI_ENGINE_ROOT)}")

    # Build sample counts & synthetic vs real breakdown per category
    per_cat_rows: List[Dict[str, Any]] = []
    insufficient_real_cats: List[str] = []
    unreliable_cats: List[str] = []

    for cat in APPROVED_CATEGORIES:
        tr_sub = train_df[train_df["category"] == cat]
        va_sub = val_df[val_df["category"] == cat]
        te_sub = test_df[test_df["category"] == cat]
        tr_real = int((tr_sub["is_synthetic"] == False).sum())
        tr_syn = int((tr_sub["is_synthetic"] == True).sum())
        va_real = int((va_sub["is_synthetic"] == False).sum())
        te_real = int((te_sub["is_synthetic"] == False).sum())

        t_rep = test_metrics["classification_report"][cat]
        v_rep = val_metrics["classification_report"][cat]

        if tr_real < 5:
            insufficient_real_cats.append(f"{cat} (train real={tr_real}, val real={va_real}, test real={te_real})")
        if t_rep["f1-score"] < 0.70 or len(te_sub) < 5:
            unreliable_cats.append(
                f"{cat} (test_f1={t_rep['f1-score']:.3f}, test_support={len(te_sub)}, train_real={tr_real})"
            )

        per_cat_rows.append(
            {
                "category": cat,
                "train_samples": int(len(tr_sub)),
                "train_real": tr_real,
                "train_synthetic": tr_syn,
                "val_samples": int(len(va_sub)),
                "val_real": va_real,
                "val_synthetic": int((va_sub["is_synthetic"] == True).sum()),
                "test_samples": int(len(te_sub)),
                "test_real": te_real,
                "test_synthetic": int((te_sub["is_synthetic"] == True).sum()),
                "val_precision": round(float(v_rep["precision"]), 4),
                "val_recall": round(float(v_rep["recall"]), 4),
                "val_f1": round(float(v_rep["f1-score"]), 4),
                "test_precision": round(float(t_rep["precision"]), 4),
                "test_recall": round(float(t_rep["recall"]), 4),
                "test_f1": round(float(t_rep["f1-score"]), 4),
            }
        )

    pd.DataFrame(per_cat_rows).to_csv(REPORTS_DIR / "classification_report.csv", index=False, encoding="utf-8")

    # Confusion matrix CSV (test.csv)
    cm_df = pd.DataFrame(
        test_metrics["confusion_matrix"],
        index=[f"true_{c}" for c in APPROVED_CATEGORIES],
        columns=[f"pred_{c}" for c in APPROVED_CATEGORIES],
    )
    cm_df.to_csv(REPORTS_DIR / "confusion_matrix.csv", encoding="utf-8")

    # training_summary.json
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_type": "TfidfVectorizer + LogisticRegression",
        "random_seed": RANDOM_SEED,
        "dataset_splits_used": {
            "train_rows": int(len(train_df)),
            "train_real": int((train_df["is_synthetic"] == False).sum()),
            "train_synthetic": int((train_df["is_synthetic"] == True).sum()),
            "validation_rows": int(len(val_df)),
            "validation_real": int((val_df["is_synthetic"] == False).sum()),
            "validation_synthetic": int((val_df["is_synthetic"] == True).sum()),
            "test_rows": int(len(test_df)),
            "test_real": int((test_df["is_synthetic"] == False).sum()),
            "test_synthetic": int((test_df["is_synthetic"] == True).sum()),
        },
        "best_hyperparameters": best_cfg,
        "top_5_validation_candidates": all_candidates[:5],
        "validation_metrics": {
            k: val_metrics[k]
            for k in (
                "accuracy",
                "macro_precision",
                "macro_recall",
                "macro_f1",
                "weighted_precision",
                "weighted_recall",
                "weighted_f1",
            )
        },
        "test_metrics": {
            k: test_metrics[k]
            for k in (
                "accuracy",
                "macro_precision",
                "macro_recall",
                "macro_f1",
                "weighted_precision",
                "weighted_recall",
                "weighted_f1",
            )
        },
        "official_source_test_in_scope_diagnostic_only": off_in_scope_eval,
        "categories_with_insufficient_real_examples": insufficient_real_cats,
        "categories_unreliable_or_low_support": unreliable_cats,
        "production_ready": False,
    }
    (REPORTS_DIR / "training_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # baseline_evaluation.md
    md_lines = [
        "# UniGuide First Baseline Model Evaluation Report",
        "",
        "> [!WARNING]",
        "> **Not Production-Ready**: This is a first TF-IDF + Logistic Regression baseline trained on **209** single-concern examples (`182` synthetic, `27` real/external).",
        "> `test.csv` (`51` rows: `37` synthetic, `14` real/external) is a small internal mixed split, **not** an independent real-world university benchmark.",
        "",
        "## 1. Model & Split Isolation",
        "",
        "- **Vectorizer**: `TfidfVectorizer` (selected via `validation.csv`)",
        "- **Classifier**: `LogisticRegression` (selected via `validation.csv`)",
        f"- **Selected Hyperparameters**: `ngram_range={tuple(best_cfg['ngram_range'])}`, `sublinear_tf={best_cfg['sublinear_tf']}`, `min_df={best_cfg['min_df']}`, `C={best_cfg['C']}`, `class_weight={best_cfg['class_weight']}`, `vocab_size={best_cfg['vocab_size']}`",
        "- **Strict Split Hygiene**: `unclear_examples.csv`, `multi_concern.csv`, and `official_source_test.csv` were excluded from training, tuning, and threshold selection.",
        "",
        "## 2. Overall Metrics",
        "",
        "| Metric | Validation (`n=57`) | Internal Test (`n=51`) |",
        "|---|---:|---:|",
        f"| **Accuracy** | {val_metrics['accuracy']:.4f} | {test_metrics['accuracy']:.4f} |",
        f"| **Macro Precision** | {val_metrics['macro_precision']:.4f} | {test_metrics['macro_precision']:.4f} |",
        f"| **Macro Recall** | {val_metrics['macro_recall']:.4f} | {test_metrics['macro_recall']:.4f} |",
        f"| **Macro F1-score** | {val_metrics['macro_f1']:.4f} | {test_metrics['macro_f1']:.4f} |",
        f"| **Weighted Precision** | {val_metrics['weighted_precision']:.4f} | {test_metrics['weighted_precision']:.4f} |",
        f"| **Weighted Recall** | {val_metrics['weighted_recall']:.4f} | {test_metrics['weighted_recall']:.4f} |",
        f"| **Weighted F1-score** | {val_metrics['weighted_f1']:.4f} | {test_metrics['weighted_f1']:.4f} |",
        "",
        "## 3. Per-Category Classification Report & Synthetic vs Real Breakdown",
        "",
        "| Category | Train (Real/Syn) | Val (Real/Syn) | Test (Real/Syn) | Val F1 | Test Prec | Test Rec | Test F1 |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ]
    for r in per_cat_rows:
        md_lines.append(
            f"| `{r['category']}` | {r['train_samples']} ({r['train_real']}/{r['train_synthetic']}) | "
            f"{r['val_samples']} ({r['val_real']}/{r['val_synthetic']}) | "
            f"{r['test_samples']} ({r['test_real']}/{r['test_synthetic']}) | "
            f"{r['val_f1']:.4f} | {r['test_precision']:.4f} | {r['test_recall']:.4f} | {r['test_f1']:.4f} |"
        )

    md_lines.extend(
        [
            "",
            "## 4. Test Set Confusion Matrix (`test.csv`)",
            "",
            "Saved to `reports/confusion_matrix.csv`.",
            "",
            "## 5. Categories With Insufficient Real Examples",
            "",
        ]
    )
    for item in insufficient_real_cats:
        md_lines.append(f"- {item}")

    md_lines.extend(
        [
            "",
            "## 6. Categories Model Cannot Reliably Learn Yet / Low Support",
            "",
        ]
    )
    if unreliable_cats:
        for item in unreliable_cats:
            md_lines.append(f"- {item}")
    else:
        md_lines.append("- None below F1 0.70 on internal test, though categories with 4–5 test samples and 0 real examples remain unverified on real student phrasing.")

    md_lines.extend(
        [
            "",
            "## 7. Read-Only Diagnostic on In-Scope Real `official_source_test.csv` Rows (Not Used for Tuning)",
            "",
            f"- Eligible in-scope real rows in `official_source_test.csv`: **{off_in_scope_eval['count']}** (`ACCOUNTS`: 4, `EXAMINATION`: 7; the other 48 rows in `official_source_test.csv` are `OUT_OF_SCOPE` / `NEEDS_CLARIFICATION` outside this closed 9-class model).",
            f"- Accuracy on those 11 real university rows: **{off_in_scope_eval.get('accuracy', 'N/A')}**",
            "",
            "| Record ID | True Category | Predicted Category | Complaint Text |",
            "|---|---|---|---|",
        ]
    )
    for row in off_in_scope_eval.get("per_row", []):
        md_lines.append(f"| `{row['record_id']}` | `{row['true']}` | `{row['pred']}` | {row['text']} |")

    md_lines.extend(
        [
            "",
            "## 8. Limitations & Next Steps",
            "",
            "- Closed-set 9-class classifier: cannot yet reject `OUT_OF_SCOPE`, trigger `NEEDS_CLARIFICATION`, or decompose `MULTI_CONCERN` without a dedicated confidence/abstention & multi-label stage.",
            "- High reliance on synthetic data (`87.1%` of `train.csv` is synthetic; `7` of `9` categories have `0–4` real training examples).",
            "- Do not connect to automatic ticket creation; human student confirmation is mandatory.",
        ]
    )

    (REPORTS_DIR / "baseline_evaluation.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print("\n[EVAL] Validation Accuracy:", val_metrics["accuracy"], "| Macro F1:", val_metrics["macro_f1"])
    print("[EVAL] Internal Test Accuracy:", test_metrics["accuracy"], "| Macro F1:", test_metrics["macro_f1"])
    return summary


if __name__ == "__main__":
    train_and_evaluate()
