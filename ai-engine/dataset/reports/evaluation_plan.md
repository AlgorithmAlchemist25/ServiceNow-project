# UniGuide Dataset Splitting & Evaluation Plan (Post-Remediation)

> [!WARNING]
> The internal `test.csv` split contains authored synthetic UniGuide examples (`is_synthetic = true`) and selective cross-domain `banking77` examples.
> Therefore, `test.csv` is **not** an independent real-world university benchmark and must not be reported as real-world generalization performance.

## Split Methodology

- **Random Seed**: `42`
- **Grouping Key**: `group_id` (preserves `Complaint_Group_ID` plus boilerplate-stripped char-ngram >= `0.72` and word-Jaccard >= `0.65` paraphrase clusters).
- **Splitting Strategy**: Group-aware `StratifiedShuffleSplit` (70% `train.csv` / 15% `validation.csv` / 15% `test.csv`) applied **only** to eligible single-concern records across the 9 UniGuide categories.
- **Official Test Isolation**: `official_source_test.csv` preserves the original `university_complaints` test split unchanged; `official_source_test_reviewed.csv` provides the manually reviewed test annotations.
- **Handling State Separation**: `multi_concern.csv` (`concern_count >= 2`) and `unclear_examples.csv` (`NEEDS_CLARIFICATION`, `OUT_OF_SCOPE`, `UNKNOWN`) are excluded from single-label classification splits.

## Split Counts

- `uniguide_dataset.csv`: **646**
- `train.csv`: **209**
- `validation.csv`: **57**
- `test.csv`: **51**
- `official_source_test.csv` (unchanged): **59**
- `official_source_test_reviewed.csv`: **59**
- `multi_concern.csv`: **31**
- `unclear_examples.csv`: **239**

## Duplicate & Leakage Summary

- Exact duplicates removed (pool): 5
- Exact duplicates removed (official test): 0
- Leakage rows removed against official test: 17
- Near-duplicate pairs clustered: 259
- Multi-record paraphrase clusters kept intact: 47
- Cross-split leakage audit zero_leakage: `True`

## Split & Coverage Warnings

- All 9 UniGuide categories meet minimum split size thresholds (`>= 10` records and `>= 3` distinct groups).
