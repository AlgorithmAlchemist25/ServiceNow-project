# UniGuide Updated Pre-Training Dataset Quality Audit (Post-Remediation)

**Audit Date**: 2026-12-11
**Baseline Comparison**: Compared against the pre-remediation snapshot documented in [pre_training_audit.md](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/pre_training_audit.md) (preserved untouched).

## 1. Before vs After Record Counts

| Metric / Split | Before Remediation | After Remediation | Change |
|---|---:|---:|---:|
| Unified dataset (`uniguide_dataset.csv`) | 701 | 646 | -55 (-40 banking77, -15 additional official-test leakage removals) |
| `train.csv` | 260 | 209 | -51 |
| `validation.csv` | 55 | 57 | +2 |
| `test.csv` | 55 | 51 | -4 |
| `official_source_test.csv` (original untouched) | 59 | 59 | 0 (SHA256 identical) |
| `official_source_test_reviewed.csv` (annotated) | N/A | 59 | New reviewed test copy |
| `multi_concern.csv` | 30 | 31 | +1 (`uc_train_328`) |
| `unclear_examples.csv` | 242 | 239 | -3 |
| `synthetic_review.csv` (`is_synthetic=True`) | 312 | 312 | 0 (25 corrupted records recovered) |
| `university_complaints` in unified | 325 | 310 | -15 (17 total official-test leakage removals vs 2 previously) |
| `banking77` in unified | 64 | 24 | -40 (tightened domain filter + cap 3/intent) |
| Remaining `pending_review` in pool | 52 | 0 | -52 (all applied or removed for leakage) |
| Remaining `pending_review` in `official_source_test.csv` | 13 | 13 | Kept unchanged; resolved in `official_source_test_reviewed.csv` |

## 2. Category Balance (Before vs After)

| Category / State | Unified Before | Unified After | Train After | Val After | Test After | Official Test (Reviewed) | Synthetic / Real |
|---|---:|---:|---:|---:|---:|---:|---|
| `ACADEMIC ADVISING` | 37 | 33 | 21 | 8 | 4 | 0 (0) | 28 syn / 5 real |
| `ACCOUNTS` | 116 | 72 | 47 | 11 | 10 | 4 (4) | 28 syn / 44 real/ext |
| `ADMINISTRATION` | 32 | 32 | 20 | 4 | 8 | 0 (0) | 28 syn / 4 real |
| `EXAMINATION` | 51 | 47 | 22 | 10 | 8 | 7 (7) | 28 syn / 19 real |
| `FINANCIAL AID` | 29 | 28 | 20 | 4 | 4 | 0 (0) | 28 syn / 0 real |
| `HOSTEL SUPPORT` | 28 | 28 | 20 | 4 | 4 | 0 (0) | 28 syn / 0 real |
| `LEARNING SUPPORT` | 28 | 28 | 19 | 4 | 5 | 0 (0) | 28 syn / 0 real |
| `TRANSPORT` | 32 | 32 | 20 | 8 | 4 | 0 (0) | 28 syn / 4 real |
| `WELLBEING SUPPORT` | 28 | 28 | 20 | 4 | 4 | 0 (0) | 28 syn / 0 real |
| `MULTI_CONCERN` | 30 | 31 | 0 | 0 | 0 | 0 (0) | 30 syn / 1 real |
| `NEEDS_CLARIFICATION` | 80 | 57 | 0 | 0 | 0 | 13 (4) | 15 syn / 42 real |
| `OUT_OF_SCOPE` | 207 | 227 | 0 | 0 | 0 | 35 (44) | 12 syn / 215 real |
| `UNKNOWN` | 3 | 3 | 0 | 0 | 0 | 0 (0) | 3 syn / 0 real |

## 3. Mapping Corrections, Excluded & Retained Records
- All **8** known false positives (`uc_train_29, 103, 177, 251` HDMI -> `OUT_OF_SCOPE`; `uc_train_47, 121, 195, 269` prayer/lunch -> `OUT_OF_SCOPE`), **4** `bKash/Nagad` suggestions (`OUT_OF_SCOPE`), and `uc_train_328` (`MULTI_CONCERN`) are corrected and logged in [mapping_corrections.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/mapping_corrections.csv).
- Total external records inspected: **14,415**; total excluded: **14,081** (logged in [excluded_records_log.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/excluded_records_log.csv)).
- `banking77` domain filter retained **24** clean payment/refund/charge rows across 8 intents (`3` each) â€” full intent breakdown in [banking77_filter_report.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/banking77_filter_report.csv).

## 4. Recovered Synthetic Examples & PII Verification
- **18 / 18** PII regression tests passed; **25 / 25** corrupted synthetic examples recovered cleanly to original text ([pii_regression_report.md](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/pii_regression_report.md)).
- `0` residual `[ID_REDACTED]`, `[EMAIL]`, `[PHONE]`, or `[URL]` tokens remain in `uniguide_dataset.csv`.
- `ug_syn_m_0010` explicitly documented as `same_department_multi_concern` in `multi_concern.csv`.

## 5. Duplicate Clusters & Split Leakage Findings
- **47** multi-record paraphrase clusters (`259` near-duplicate pairs) consolidated via boilerplate-stripped TF-IDF (`>= 0.72`) + Word Jaccard (`>= 0.65` with char floor `>= 0.58`), documented in [duplicate_cluster_report.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/duplicate_cluster_report.csv).
- **17** training-pool paraphrases matching `official_source_test.csv` were caught and removed.
- **0** `group_id` overlaps, **0** exact overlaps, and **0** near-duplicate hits across all 6 split combinations (`train`/`validation`/`test`/`official_source_test`); max cross-split char similarity is `0.5814` ([split_leakage_report.md](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/split_leakage_report.md)).

## 6. Manual Review & Licence Status
- All **65** previously `pending_review` records are accounted for: **61** applied via [manual_review_application_report.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/manual_review_application_report.csv) and **4** (`uc_train_20, 168, 171, 242`) removed as duplicates/paraphrases of `official_source_test.csv`.
- Original `official_source_test.csv` remained byte-for-byte unchanged; `official_source_test_reviewed.csv` provides the annotated version (`44` `OUT_OF_SCOPE`, `7` `EXAMINATION`, `4` `ACCOUNTS`, `4` `NEEDS_CLARIFICATION`).
- **Licence / Source Limitations (Important)**:
  - `university_complaints` & `banking77`: `CC BY 4.0`.
  - `student_help`: remains excluded (`1,000` rows) due to unclear licence.
  - `customer_support` (Kaggle): remains `missing_manual_download_required` (no files in `dataset/raw/customer_support/`).
  - **Not Production-Ready**: `FINANCIAL AID`, `HOSTEL SUPPORT`, `LEARNING SUPPORT`, and `WELLBEING SUPPORT` currently have `0` real single-concern examples in `train`/`validation`/`test`, so baseline models must be evaluated with synthetic-vs-real ablations and real university ticket collection before production rollout.

---

## Final Decision

**READY FOR BASELINE TRAINING**
