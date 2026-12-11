# UniGuide First Baseline Model Evaluation Report

> [!WARNING]
> **Not Production-Ready**: This is a first TF-IDF + Logistic Regression baseline trained on **209** single-concern examples (`182` synthetic, `27` real/external).
> `test.csv` (`51` rows: `37` synthetic, `14` real/external) is a small internal mixed split, **not** an independent real-world university benchmark.

## 1. Model & Split Isolation

- **Vectorizer**: `TfidfVectorizer` (selected via `validation.csv`)
- **Classifier**: `LogisticRegression` (selected via `validation.csv`)
- **Selected Hyperparameters**: `ngram_range=(1, 2)`, `sublinear_tf=False`, `min_df=2`, `C=2.0`, `class_weight=balanced`, `vocab_size=542`
- **Strict Split Hygiene**: `unclear_examples.csv`, `multi_concern.csv`, and `official_source_test.csv` were excluded from training, tuning, and threshold selection.

## 2. Overall Metrics

| Metric | Validation (`n=57`) | Internal Test (`n=51`) |
|---|---:|---:|
| **Accuracy** | 0.7719 | 0.7843 |
| **Macro Precision** | 0.8366 | 0.8300 |
| **Macro Recall** | 0.7611 | 0.8056 |
| **Macro F1-score** | 0.7536 | 0.7940 |
| **Weighted Precision** | 0.8350 | 0.8212 |
| **Weighted Recall** | 0.7719 | 0.7843 |
| **Weighted F1-score** | 0.7652 | 0.7793 |

## 3. Per-Category Classification Report & Synthetic vs Real Breakdown

| Category | Train (Real/Syn) | Val (Real/Syn) | Test (Real/Syn) | Val F1 | Test Prec | Test Rec | Test F1 |
|---|---|---|---|---:|---:|---:|---:|
| `ACADEMIC ADVISING` | 21 (1/20) | 8 (4/4) | 4 (0/4) | 0.5714 | 0.6667 | 1.0000 | 0.8000 |
| `ACCOUNTS` | 47 (26/21) | 11 (8/3) | 10 (6/4) | 0.8148 | 0.7500 | 0.9000 | 0.8182 |
| `ADMINISTRATION` | 20 (0/20) | 4 (0/4) | 8 (4/4) | 0.8889 | 0.8750 | 0.8750 | 0.8750 |
| `EXAMINATION` | 22 (0/22) | 10 (8/2) | 8 (4/4) | 0.7500 | 0.7500 | 0.3750 | 0.5000 |
| `FINANCIAL AID` | 20 (0/20) | 4 (0/4) | 4 (0/4) | 0.4000 | 1.0000 | 0.7500 | 0.8571 |
| `HOSTEL SUPPORT` | 20 (0/20) | 4 (0/4) | 4 (0/4) | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `LEARNING SUPPORT` | 19 (0/19) | 4 (0/4) | 5 (0/5) | 0.5000 | 1.0000 | 0.6000 | 0.7500 |
| `TRANSPORT` | 20 (0/20) | 8 (4/4) | 4 (0/4) | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `WELLBEING SUPPORT` | 20 (0/20) | 4 (0/4) | 4 (0/4) | 0.8571 | 0.4286 | 0.7500 | 0.5455 |

## 4. Test Set Confusion Matrix (`test.csv`)

Saved to `reports/confusion_matrix.csv`.

## 5. Categories With Insufficient Real Examples

- ACADEMIC ADVISING (train real=1, val real=4, test real=0)
- ADMINISTRATION (train real=0, val real=0, test real=4)
- EXAMINATION (train real=0, val real=8, test real=4)
- FINANCIAL AID (train real=0, val real=0, test real=0)
- HOSTEL SUPPORT (train real=0, val real=0, test real=0)
- LEARNING SUPPORT (train real=0, val real=0, test real=0)
- TRANSPORT (train real=0, val real=4, test real=0)
- WELLBEING SUPPORT (train real=0, val real=0, test real=0)

## 6. Categories Model Cannot Reliably Learn Yet / Low Support

- ACADEMIC ADVISING (test_f1=0.800, test_support=4, train_real=1)
- EXAMINATION (test_f1=0.500, test_support=8, train_real=0)
- FINANCIAL AID (test_f1=0.857, test_support=4, train_real=0)
- HOSTEL SUPPORT (test_f1=1.000, test_support=4, train_real=0)
- TRANSPORT (test_f1=1.000, test_support=4, train_real=0)
- WELLBEING SUPPORT (test_f1=0.545, test_support=4, train_real=0)

## 7. Read-Only Diagnostic on In-Scope Real `official_source_test.csv` Rows (Not Used for Tuning)

- Eligible in-scope real rows in `official_source_test.csv`: **11** (`ACCOUNTS`: 4, `EXAMINATION`: 7; the other 48 rows in `official_source_test.csv` are `OUT_OF_SCOPE` / `NEEDS_CLARIFICATION` outside this closed 9-class model).
- Accuracy on those 11 real university rows: **0.9091**

| Record ID | True Category | Predicted Category | Complaint Text |
|---|---|---|---|
| `uc_test_14` | `EXAMINATION` | `EXAMINATION` | The maximum obtainable grade point for the Improvement Exam of any course has been set to 3.5. It should be increased to 4.00. |
| `uc_test_74` | `EXAMINATION` | `EXAMINATION` | The quiz questions often do not align with the lecture material, which unfairly puts students at a disadvantage and reflects poor planning or oversight by the course organizers. |
| `uc_test_88` | `EXAMINATION` | `EXAMINATION` | The maximum obtainable grade point for the Improvement Exam of any course has been set to 3.5. It should be increased to 4.00. Needs attention. |
| `uc_test_148` | `EXAMINATION` | `EXAMINATION` | The quiz questions regularly do not align with the lecture material, which inequitably puts students at a setback and reflects inadequate planning or oversight by the course organizers. |
| `uc_test_162` | `EXAMINATION` | `FINANCIAL AID` | The maximum obtainable grade point for the Improvement Exam of any course has been set to 3.5. It should be increased to 4.00. Requesting a quick check. |
| `uc_test_236` | `EXAMINATION` | `EXAMINATION` | The maximum obtainable grade point for the Improvement Exam of any course has been set to 3.5. It should be increased to 4.00. This is affecting regular activities. |
| `uc_test_296` | `EXAMINATION` | `EXAMINATION` | The quiz questions frequently do not align with the lecture material, which in an unfair way puts students at a setback and reflects inadequate planning or oversight by the course organizers. |
| `uc_test_329` | `ACCOUNTS` | `ACCOUNTS` | Different staff members provide conflicting fee information. |
| `uc_test_335` | `ACCOUNTS` | `ACCOUNTS` | Duplicate charges appeared in some student accounts. |
| `uc_test_345` | `ACCOUNTS` | `ACCOUNTS` | Students cannot check payment history easily. |
| `uc_test_346` | `ACCOUNTS` | `ACCOUNTS` | Staff availability is limited during peak payment time |

## 8. Limitations & Next Steps

- Closed-set 9-class classifier: cannot yet reject `OUT_OF_SCOPE`, trigger `NEEDS_CLARIFICATION`, or decompose `MULTI_CONCERN` without a dedicated confidence/abstention & multi-label stage.
- High reliance on synthetic data (`87.1%` of `train.csv` is synthetic; `7` of `9` categories have `0–4` real training examples).
- Do not connect to automatic ticket creation; human student confirmation is mandatory.
