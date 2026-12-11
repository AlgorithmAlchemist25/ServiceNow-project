# UniGuide Custom Synthetic Dataset Generation Summary

> [!IMPORTANT]
> Every record documented here was authored specifically for UniGuide (`is_synthetic = true`).
> These examples are **not** real university survey complaints and are kept strictly identifiable via `is_synthetic = true` and `source = uniguide_synthetic`.

- **Total Synthetic Records Generated**: 312
- **Single-Concern UniGuide Category Records**: 252
- **Multi-Concern Records (`MULTI_CONCERN`)**: 30
- **Unclear / Out-of-Scope Records (`NEEDS_CLARIFICATION`, `OUT_OF_SCOPE`, `UNKNOWN`)**: 30

## Category Breakdown

| Category / State | Department | Count |
|---|---|---:|
| `MULTI_CONCERN` | MULTIPLE | 30 |
| `LEARNING SUPPORT` | Learning Support Centre | 28 |
| `FINANCIAL AID` | Scholarship Office | 28 |
| `ACCOUNTS` | Accounts Office | 28 |
| `ACADEMIC ADVISING` | Academic Office | 28 |
| `EXAMINATION` | Examination Cell | 28 |
| `ADMINISTRATION` | Administrative Office | 28 |
| `TRANSPORT` | Transport Office | 28 |
| `HOSTEL SUPPORT` | Hostel Office | 28 |
| `WELLBEING SUPPORT` | Counselling Centre | 28 |
| `NEEDS_CLARIFICATION` | NONE | 15 |
| `OUT_OF_SCOPE` | NONE | 12 |
| `UNKNOWN` | NONE | 3 |

## Linguistic Style Diversity

| Style | Count |
|---|---:|
| `formal` | 86 |
| `informal` | 76 |
| `long` | 21 |
| `short` | 48 |
| `tanglish` | 52 |
| `typo_grammar` | 29 |

## Quality Checks Performed

- Verified non-empty, non-corrupted cleaned text for 100% of generated records.
- Verified zero exact normalized text duplicates across all generated records.
- Verified balanced coverage across all 9 UniGuide categories (28 examples per category).
- Verified wellbeing examples request human counselling support without medical/psychological diagnosis.
- Saved full synthetic review file to `dataset/processed/synthetic_review.csv`.
