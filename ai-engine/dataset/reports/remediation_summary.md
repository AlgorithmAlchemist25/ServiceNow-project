# UniGuide Dataset Remediation Summary

**Date**: 2026-12-11
**Pipeline Status**: Rebuilt end-to-end from raw sources (`run_pipeline.py --skip-download`), verified idempotent across consecutive executions. No ML model was trained.

## Issues Remediated

1. **Issue 1 â€“ PII Regex False Positives (`src/clean_data.py`)**:
   - Bounded `ROLL_OR_STUDENT_ID_RE`, `AADHAAR_OR_SSN_RE`, and `PAN_ID_RE`, and extended `PHONE_RE` for `+91` 5-5 mobile numbers.
   - Passed **18 / 18** PII regression tests.
   - Recovered **25 / 25** corrupted synthetic records (`21` Tanglish `pan*` words + `4` `"student ID card"` phrases); `0` unrecoverable.

2. **Issue 2 â€“ Incorrect Category Mappings (`src/map_labels.py`)**:
   - **4 HDMI cable complaints** (`uc_train_29`, `103`, `177`, `251`) corrected from `EXAMINATION` to `OUT_OF_SCOPE` via word-boundary regex + hardware keyword exclusion.
   - **4 prayer/lunch routine complaints** (`uc_train_47`, `121`, `195`, `269`) corrected from `ACADEMIC ADVISING` to `OUT_OF_SCOPE`.
   - **`uc_train_328`** (*"Scholarship adjustments are not reflected in fee statements."*) moved from forced single-label `FINANCIAL AID` to `MULTI_CONCERN` (`FINANCIAL AID -> Scholarship Office | ACCOUNTS -> Accounts Office`) in `multi_concern.csv`.
   - **4 bKash/Nagad vendor suggestions** (`uc_train_41`, `115`, `189`, `263`) corrected from `ACCOUNTS` to `OUT_OF_SCOPE`.
   - Documented all **88** before-vs-after record corrections/exclusions in [mapping_corrections.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/mapping_corrections.csv).

3. **Issue 3 â€“ Cross-Split Paraphrase Leakage (`src/detect_duplicates.py`, `src/split_data.py`)**:
   - Stripped trailing boilerplate suffixes only during similarity comparison (preserving original dataset text).
   - Combined character n-gram TF-IDF cosine similarity (`>= 0.72`) and word-level Jaccard similarity (`>= 0.65` with char floor `>= 0.58`).
   - Clustered **259** near-duplicate pairs into **47** multi-record `group_id` clusters.
   - Eliminated all **3** previously reported `train`/`test` leakage pairs (`uc_train_47` & `uc_train_195` now clustered in `uc_grp_43` under `unclear_examples`; `uc_train_84` & `uc_train_232` clustered together in `validation`; `b77_train_5548` excluded by cap while `b77_train_5542` is in `train`).
   - Detected and removed **17** training-pool paraphrases of `official_source_test.csv` that carried differing `Complaint_Group_ID`s in the raw dataset.
   - Verified `Zero Leakage Confirmed: True` across all 6 split pairs in [split_leakage_report.md](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/split_leakage_report.md).

4. **Issue 4 â€“ `banking77` Domain Noise & Class Balance (`src/map_labels.py`)**:
   - Excluded currency (`$`, `Â£`, `â‚¬`), country/international (`France`, `EU`, `UK`), retail/shopping (`buy`, `purchase`, `seller`), P2P (`friend`, `person`), `app`/`card`, and `survey` noise (`408` rows excluded as domain noise).
   - Reduced `BANKING_MAX_PER_INTENT` from `8` to `3`, reducing `banking77` contribution from **64** to **24** clean rows and `ACCOUNTS` total from **116** (`79` train) to **72** (`47` train).
   - Documented per-intent counts in [banking77_filter_report.csv](file:///c:/Users/YUVAN/.gemini/antigravity/scratch/ServiceNow-project/ServiceNow-project/ai-engine/dataset/reports/banking77_filter_report.csv).

5. **Issue 5 â€“ Manual Review Decisions & Same-Dept Multi-Concern (`src/split_data.py`, `src/create_custom_data.py`)**:
   - Applied **61** manual review decisions (`48` in `training_unclear_pool`: `19` -> `OUT_OF_SCOPE`, `29` -> `reviewed_keep_for_clarification`; `13` in `official_source_test_reviewed.csv`: `9` -> `OUT_OF_SCOPE`, `4` -> `NEEDS_CLARIFICATION`), while the other **4** `pending_review` rows (`uc_train_20, 168, 171, 242`) were removed as paraphrases of `official_source_test.csv` (`61 + 4 = 65`).
   - Preserved original `official_source_test.csv` **byte-for-byte unchanged** (`SHA256: BA4475CFEEA658F51442D56930813457FC8A46FE14D7E426B66DB22CD97990C0`).
   - Annotated `ug_syn_m_0010` explicitly with `scope=same_department_multi_concern` in `multi_concern.csv` (`31` total multi-concern rows).
