# UniGuide Synthetic Data Quality Report (Task 4)

## Overview
- **Files Audited**: `dataset/processed/synthetic_review.csv` (`312` rows) and `is_synthetic == True` rows in `dataset/processed/uniguide_dataset.csv` (`312` rows; exact 1:1 ID match).
- **Breakdown**:
  - Single-concern across 9 UniGuide categories: **252** (`28` per category)
  - Multi-concern (`MULTI_CONCERN`): **30**
  - Unclear / Out-of-scope (`NEEDS_CLARIFICATION`: 15, `OUT_OF_SCOPE`: 12, `UNKNOWN`: 3): **30**
- **Word Length**: min `2`, median `12.0`, max `29` words.

## Audit Checks

### 1. Critical Defect: PII Regex Over-Redaction (`25` Corrupted Synthetic Records)
`PERSONAL_ID_RE` in `src/clean_data.py` uses `\b(?:...|student\s*id|...|pan)\s*[:#-]?\s*[A-Za-z0-9-]{4,}\b`, which has no separator/digit requirement after `pan` or `student id`. As a result, **25 of 312 synthetic records (8.0%)** were corrupted:
- **21 Tamil-English (Tanglish) records** had verbs starting with `pan...` (`panrathu`, `pannunga`, `panniten`, `pannanum`, `pannalam`, `pannikalam`) replaced with `[ID_REDACTED]` (e.g., `"Sir konjam help [ID_REDACTED] urgent ah."`, `"Enaku bank loan ku bonafide certificate venum, eppadi apply [ID_REDACTED]?"`).
- **4 `"student ID card"` records** (`ug_syn_s_0143`, `ug_syn_s_0164`, `ug_syn_m_0008`, `ug_syn_m_0019`) had `"student ID card"` replaced with `[ID_REDACTED]` (e.g., `"Lost my [ID_REDACTED]."`).

### 2. Repeated Sentence Patterns & Realism
- Top 3-word opening is `"i would like"` (only **4** occurrences across 312 rows), followed by `"is there a"` (3).
- Top overall trigram is `"would like to"` (**8** occurrences).
- Only **1** synthetic-to-synthetic pair exceeded char-ngram TF-IDF cosine similarity `>= 0.65` (`sim = 0.654`, `ug_syn_m_0029` vs `ug_syn_s_0229`), and that similarity was inflated by both containing `[ID_REDACTED]`.
- **Verdict on Repetition**: No template-spam or repetitive inflation detected. Examples read realistically across formal, informal, short, long, typo/poor-grammar, and Tanglish styles.

### 3. Similarity to Existing Real Examples
- Maximum char-ngram TF-IDF similarity between any synthetic record and any real external record is **`0.526`** (`ug_syn_s_0204` *"Evening bus overcrowded."* vs `uc_train_363` *"Motorcycle parking area is overcrowded."*).
- No synthetic records copy or paraphrase existing external rows.

### 4. Tamil-English (Tanglish) Message Quality
- **52** Tanglish records cover all 9 categories, multi-concern, and clarification states using natural campus code-switching (*"Enaku intha semester scholarship innum credit aagala..."*, *"Hostel B block la 2 days ah thanni varala..."*).
- **21 of 52 (40.4%)** are currently damaged by the `pan*` -> `[ID_REDACTED]` bug and **must** be regenerated after fixing `PERSONAL_ID_RE`.

### 5. Multi-Concern & Unclear Examples Check
- All **30** `multi_concern.csv` rows have `concern_count` between `2` and `3`.
- **Finding (`ug_syn_m_0010`)**: *"Hostel fan broken since last week and i also need to apply for room shift to another block."* contains two distinct requests (maintenance + room shift), but both route to the **same** department (`HOSTEL SUPPORT -> Hostel Office`), whereas the other 29 span 2–3 distinct departments. This is valid as a multi-issue message, but should be explicitly documented as same-department multi-concern vs cross-department multi-concern.
- All **30** synthetic unclear/OOS rows (`15 NEEDS_CLARIFICATION`, `12 OUT_OF_SCOPE`, `3 UNKNOWN`) are appropriately separated in `unclear_examples.csv` and never enter `train.csv`, `validation.csv`, or `test.csv`.
- **Safety Check (`WELLBEING SUPPORT`)**: All 28 `WELLBEING SUPPORT` synthetic records ask for counselling/personal support without diagnosing mental health conditions.
