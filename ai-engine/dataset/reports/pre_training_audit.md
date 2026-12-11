# UniGuide Pre-Training Dataset Quality Audit

**Audit Date**: 2026-12-11
**Scope**: Full audit of `ai-engine/dataset/processed/`, `ai-engine/dataset/raw/`, and `ai-engine/dataset/reports/` prior to any ML model training.
**Related Reports**:
- [manual_review_report.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/manual_review_report.csv) (all 65 `pending_review` records)
- [category_quality_review.md](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/category_quality_review.md)
- [synthetic_quality_report.md](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/synthetic_quality_report.md)

---

## 1. Dataset Reliability & Count Verification

Independent verification across all 8 processed CSV files confirmed exact internal arithmetic consistency and zero missing values, invalid categories, invalid department mappings, or exact duplicate texts:

| File | Verified Rows | Synthetic | Non-Synthetic | Exact Dup Text | Missing Values | Invalid Cat/Dept |
|---|---:|---:|---:|---:|---:|---:|
| `uniguide_dataset.csv` | 701 | 312 | 389 | 0 | 0 | 0 / 0 |
| `train.csv` | 260 | 180 | 80 | 0 | 0 | 0 / 0 |
| `validation.csv` | 55 | 39 | 16 | 0 | 0 | 0 / 0 |
| `test.csv` | 55 | 33 | 22 | 0 | 0 | 0 / 0 |
| `official_source_test.csv` | 59 | 0 | 59 | 0 | 0 | 0 / 0 |
| `multi_concern.csv` | 30 | 30 | 0 | 0 | 0 | 0 / 0 |
| `unclear_examples.csv` | 242 | 30 | 212 | 0 | 0 | 0 / 0 |
| `synthetic_review.csv` | 312 | 312 | 0 | 0 | 0 | 0 / 0 |

- Partition check: `260 + 55 + 55 + 59 + 30 + 242 = 701` (exact match with `uniguide_dataset.csv` and `pipeline_validation_summary.json`).
- **Reliability Limitation**: Only **325** real university complaint rows (`university_complaints`) are present, and only **65** of those map into the 9 UniGuide categories (the remaining 260 are `OUT_OF_SCOPE` or `NEEDS_CLARIFICATION`). Three categories (`LEARNING SUPPORT`, `HOSTEL SUPPORT`, `WELLBEING SUPPORT`) have **0** real records.

## 2. Category Balance

- In the single-concern unified pool (`train + validation + test + official_source_test`), `ACCOUNTS` has **116** records (`79` in `train.csv`) while the other 8 categories have **28â€“51** records (`20â€“28` in `train.csv`).
- In `official_source_test.csv` (59 rows), only **11** rows belong to the 9 UniGuide categories (`EXAMINATION`: 7, `ACCOUNTS`: 4), while **35** are `OUT_OF_SCOPE` and **13** are `NEEDS_CLARIFICATION`. Seven of the nine UniGuide categories have **0** rows in `official_source_test.csv`.

## 3. Mapping Issues Found

1. **Critical Mislabel (`EXAMINATION`, 4 rows)**: `uc_train_29`, `uc_train_103`, `uc_train_177`, `uc_train_251` (*"HDMI cables in theory classrooms are mostly faulty... resulting in loss of lecture time."*) were mapped to `EXAMINATION` (and placed in `test.csv`) because `"result"` matched as a substring inside `"resulting"`. These are IT/AV hardware issues (`OUT_OF_SCOPE`).
2. **Mis-scoped Routine Complaints (`ACADEMIC ADVISING`, 4 rows)**: `uc_train_47`, `uc_train_121`, `uc_train_195`, `uc_train_269` (*"The routine does not allocate time for prayers and lunch."*) were mapped to `ACADEMIC ADVISING` due to `"routine"` keyword matching, rather than `OUT_OF_SCOPE` / `NEEDS_CLARIFICATION`.
3. **Domain Mismatch in `banking77` (`ACCOUNTS`, 64 rows)**: Selected `banking77` rows still include retail/P2P/foreign-currency/survey-typo sentences (`"$1"`, `"Â£1"`, `"France"`, `"EU transfers"`, `"buy something online"`, `"standard survey"`).
4. **Cross-Category Boundary Cases**:
   - `uc_train_328` (*"Scholarship adjustments are not reflected in fee statements."*) touches both `FINANCIAL AID` and `ACCOUNTS`.
   - `uc_train_41`, `115`, `189`, `263` (*"bKash or Nagad merchant inside the university"*) are campus vendor suggestions mapped to `ACCOUNTS`.

## 4. Synthetic Data Quality

- **Diversity & Realism**: Strong style coverage (`formal`: 86, `informal`: 76, `tanglish`: 52, `short`: 48, `typo_grammar`: 29, `long`: 21), low n-gram repetition, max synthetic-to-real similarity `0.526`, and safe non-diagnostic `WELLBEING SUPPORT` examples.
- **Critical Defect (`25` corrupted texts)**: `PERSONAL_ID_RE` in `src/clean_data.py` corrupted **21 Tanglish records** (`panrathu`, `pannunga`, `panniten`, etc. -> `[ID_REDACTED]`) and **4 `"student ID card"` records** (`"student ID card"` -> `"[ID_REDACTED]"`).

## 5. Data Split & Leakage Audit

- **Group ID Isolation**: Zero `group_id` overlap across `train.csv`, `validation.csv`, `test.csv`, and `official_source_test.csv`.
- **Official Test Isolation**: Zero exact or near-duplicate (`sim >= 0.70`) overlap between `official_source_test.csv` and `train.csv`/`validation.csv`/`test.csv`.
- **Multi-Concern & Unclear Isolation**: `train.csv`, `validation.csv`, and `test.csv` contain 0 `MULTI_CONCERN`, `NEEDS_CLARIFICATION`, `OUT_OF_SCOPE`, or `UNKNOWN` rows; all `is_synthetic` rows are explicitly tagged.
- **Leakage Defect Found (`train.csv` vs `test.csv`)**: At TF-IDF char-ngram similarity `>= 0.70`, **3 near-duplicate paraphrase pairs** leaked across `train.csv` and `test.csv` because boilerplate suffixes (`"This is affecting regular activities."`, `"Please look into it."`) dropped similarity below `0.85` and raw `Complaint_Group_ID`s differed:
  - `uc_train_47` (`train`, `uc_grp_43`) vs `uc_train_195` (`test`, `uc_grp_97`) â€” `sim = 0.746`
  - `uc_train_84` (`train`, `uc_grp_9`) vs `uc_train_232` (`test`, `uc_grp_107`) â€” `sim = 0.773`
  - `b77_train_5542` (`train`) vs `b77_train_5548` (`test`) â€” `sim = 0.721`

## 6. Licence Limitations & Kaggle Status

- `university_complaints` (`332` rows) and `banking77` (`13,083` rows): `CC BY 4.0` (usable with attribution).
- `student_help` (`1,000` rows): No declared licence on Hugging Face; correctly kept separate and excluded from distributable splits.
- `customer_support` (Kaggle `suraj520/customer-support-ticket-dataset`): Checked `dataset/raw/customer_support/` â€” `customer_support_tickets.csv` is **missing** (only `.gitkeep` and `download_metadata.json` exist). Marked `missing_manual_download_required`; no records fabricated.

## 7. Manual Review Requirements (`65` Pending Records)

All **65** `pending_review` records (`52` in `unclear_examples.csv`, `13` in `official_source_test.csv`) were individually reviewed and documented in [manual_review_report.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/manual_review_report.csv):
- **32 records** recommended `exclude` (from single-concern 9-class training; keep as `OUT_OF_SCOPE`): faculty quality, research facilities, group-project grouping, ShaPa day, teacher evaluation timing, semester break calendar, parking basement lighting.
- **33 records** recommended `keep_for_clarification`:
  - `21` campus parking complaints (`Transport & Parking`) pending university routing policy (`OUT_OF_SCOPE` vs `TRANSPORT`).
  - `4` early-ending class complaints (`CSE 1206`) pending Academic Office vs Department Head policy.
  - `4` senior co-curricular pressure complaints (`Proctorial | Student Welfare`).
  - `4` sensitive interpersonal conduct/harassment complaints (`Proctorial | Counseling`) requiring safe human escalation.

## 8. Readiness for Model Training & Specific Issues That Must Be Fixed First

This dataset is **not production-ready** and **not yet ready for baseline training** until the following concrete defects are fixed:

1. **Fix `PERSONAL_ID_RE` in `src/clean_data.py`**: Require explicit separator/digit patterns (e.g., `pan\s*[:#-]\s*[A-Z]{5}\d{4}[A-Z]` and `student\s*id\s*[:#-]?\s*(?=\S*\d)[A-Za-z0-9-]{4,}`) so Tamil-English `"pan*"` verbs and `"student ID card"` are never redacted (fixes **25** corrupted records).
2. **Fix Keyword Substring & Mapping Rules in `src/map_labels.py`**:
   - Use word boundaries (`\bresult(s)?\b`) and ignore `Technical/IT` hardware complaints (`HDMI`, `projector`, `wifi`, `lab`) so the **4** faulty HDMI cable complaints map to `OUT_OF_SCOPE` instead of `EXAMINATION`.
   - Remove generic `"routine"` auto-mapping for prayer/lunch break complaints (`4` rows -> `OUT_OF_SCOPE` / `NEEDS_CLARIFICATION`).
   - Re-evaluate `uc_train_328` (*"Scholarship adjustments are not reflected in fee statements"*) as `MULTI_CONCERN` or clarify single-label rule, and re-evaluate `bKash/Nagad merchant` suggestions (`4` rows).
3. **Tighten Cross-Split Near-Duplicate Clustering in `src/detect_duplicates.py`**: Strip boilerplate suffixes (`"Please look into it."`, `"This is affecting regular activities."`, `"Needs attention."`, `"Kindly verify and take action."`, `"Would appreciate a resolution soon."`, `"Requesting a quick check."`) before clustering, or lower clustering threshold / add word-overlap Jaccard check so `uc_train_84` & `uc_train_232` and `uc_train_47` & `uc_train_195` never split across `train.csv` and `test.csv`.
4. **Filter & Rebalance `banking77` Supplementary Data**: Filter out `$1`/`Â£1`/France/EU/online-purchase/survey-typo rows and reduce the `banking77` cap (e.g., `3â€“4` clean generic payment-failure/refund rows per intent) so `ACCOUNTS` is balanced with the other 8 categories.
5. **Apply `manual_review_report.csv` Decisions**: Finalize whether campus parking and class-conduct complaints remain `OUT_OF_SCOPE` or map to university-configured departments, and clarify `ug_syn_m_0010` (same-department two-issue `HOSTEL SUPPORT` example).

---

## Final Decision

**NOT READY â€“ FIX THESE ISSUES FIRST**
