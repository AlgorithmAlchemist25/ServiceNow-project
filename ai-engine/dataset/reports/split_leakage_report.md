# UniGuide Split & Leakage Verification Report

- **Character TF-IDF Threshold**: `>= 0.72` (after comparison-only boilerplate stripping)
- **Word Jaccard + Char Floor Threshold**: `word_jaccard >= 0.65` AND `char_sim >= 0.58`
- **Zero Leakage Confirmed**: `True`

## Cross-Split Audit Table

| Split A | Split B | `group_id` Overlap | Exact Overlap | Near-Duplicate Hits | Max Char Sim |
|---|---|---:|---:|---:|---:|
| `train` | `validation` | 0 | 0 | 0 | 0.5814 |
| `train` | `test` | 0 | 0 | 0 | 0.5577 |
| `validation` | `test` | 0 | 0 | 0 | 0.4614 |
| `train` | `official_source_test` | 0 | 0 | 0 | 0.3749 |
| `validation` | `official_source_test` | 0 | 0 | 0 | 0.3401 |
| `test` | `official_source_test` | 0 | 0 | 0 | 0.2724 |
