# UniGuide Intelligent AI Triage Engine Documentation

> [!IMPORTANT]
> The UniGuide Triage Engine wraps the experimental TF-IDF + Logistic Regression baseline model (`models/tfidf_vectorizer.joblib` and `models/logistic_regression.joblib`).
> It recommends departments with conservative safety guards and **never** creates support tickets automatically without human confirmation.

## 1. Architecture

Modular components inside `ai-engine/src/`:
- **`triage_config.py`**: Loads `dataset/mappings/department_mapping.json`, normalizes category names (`FINANCIAL AID` → `FINANCIAL_AID`), and defines configurable routing thresholds.
- **`confidence.py`**: Validates classifier probability outputs (shape, finiteness, normalization, known classes) and evaluates confidence + margin + matched domain-token thresholds.
- **`concern_detector.py`**: Detects out-of-scope requests and separates multi-concern inputs into candidate clauses for independent scoring by the fitted baseline model.
- **`clarification.py`**: Builds grounded, non-diagnostic explanations and targeted follow-up clarification questions.
- **`response_schema.py`**: Pydantic models (`TriageResponse`, `ConcernRecommendation`) enforcing strict response structure and safety invariants.
- **`triage_engine.py`**: Main `UniGuideTriageEngine` orchestration and CLI entry point.

Reused existing modules (unchanged):
- `clean_data.py` (`clean_text` for whitespace normalization and PII masking while preserving negation and Tanglish)
- `models/tfidf_vectorizer.joblib` & `models/logistic_regression.joblib`

## 2. Processing Workflow

1. **Input Sanitization (`clean_data.clean_text`)**: Masks emails, phone numbers, URLs, and bounded personal IDs while preserving Tanglish verbs (`panrathu`, `pannunga`) and negation words. Empty/whitespace/placeholder inputs immediately return `NEEDS_CLARIFICATION`.
2. **Model Inference & Validation (`confidence.validate_model_probabilities`)**: Runs the fitted TF-IDF vectorizer + Logistic Regression classifier on cleaned text and verifies finite, normalized probabilities over known categories. Invalid model outputs safely fall back to `NEEDS_CLARIFICATION` with `human_review_required = true`.
3. **Out-of-Scope Detection (`concern_detector.detect_out_of_scope`)**: Checks for creative/general non-university prompts, explicitly excluded campus IT/facility topics (Wi-Fi, projectors, HDMI, canteen, gym, non-hostel washrooms/AC), or zero domain-vocabulary match without university hints.
4. **Multi-Concern Decomposition (`concern_detector.detect_multi_concern`)**: Splits messages on conjunctions/separators (`;`, `and`, `and also`, `as well as`, `plus`), scores each clause with the fitted model, and returns `MULTI_CONCERN` only when two or more distinct categories pass clause thresholds. Unseparable multi-issue phrases return `NEEDS_CLARIFICATION`.
5. **Confidence Gate (`confidence.evaluate_confidence`)**: Checks top probability, top-2 probability margin, and matched domain-token count. Insufficient confidence returns `NEEDS_CLARIFICATION` with a tailored follow-up question.
6. **Department Mapping & Safety Flags**: Maps each accepted category using `department_mapping.json`, sets `human_confirmation_required = true` on all responses, and sets `human_review_required = true` for `WELLBEING_SUPPORT`, `MULTI_CONCERN`, `NEEDS_CLARIFICATION`, and borderline predictions (`< 0.34`).
7. **Schema Validation (`response_schema.TriageResponse`)**: Validates all invariants before returning JSON.

## 3. Category & Department Handling

| Category | Configured Department | Notes |
|---|---|---|
| `ACADEMIC_ADVISING` | `Academic Office` | Attendance, course registration, advising, withdrawal |
| `LEARNING_SUPPORT` | `Learning Support Centre` | Subject tutoring, study guidance, assignment support |
| `FINANCIAL_AID` | `Scholarship Office` | Scholarship delays, eligibility, disbursement |
| `ACCOUNTS` | `Accounts Office` | Fee payments, receipts, balance, refunds |
| `EXAMINATION` | `Examination Cell` | Hall tickets, exam registration, results, revaluation |
| `ADMINISTRATION` | `Administrative Office` | Bonafide certificates, ID cards, student records |
| `HOSTEL_SUPPORT` | `Hostel Office` | Hostel water supply, maintenance, room allocation |
| `TRANSPORT` | `Transport Office` | Bus timing, route issues, bus pass |
| `WELLBEING_SUPPORT` | `Counselling Centre` | Always requires human review; zero clinical diagnosis |

Handling states (`OUT_OF_SCOPE`, `NEEDS_CLARIFICATION`, `MULTI_CONCERN`, `UNKNOWN`) are returned via `status` and never treated as university departments.

## 4. Confidence Strategy (Grounded on `validation.csv`)

Thresholds were selected empirically on `dataset/processed/validation.csv` (`n=57`) without using `test.csv` or `official_source_test.csv`:
- Correct `validation.csv` predictions (`44/57`): median top probability `0.2899` (`p25 = 0.2360`), median top-2 margin `0.1470`.
- Incorrect `validation.csv` predictions (`13/57`): median top probability `0.2005` (`p75 = 0.2512`), median top-2 margin `0.0429`.
- Chosen defaults in `TriageConfig`:
  - `min_confidence = 0.28` and `min_margin = 0.06` → accepts `26/57` (`45.6%`) of validation rows at **`92.3%` precision** (`24/26` correct).
  - `high_confidence = 0.45` → `100.0%` precision on `validation.csv` (`7/7` correct).
  - `borderline_review_threshold = 0.34` → flags moderate-confidence predictions (`0.28–0.34`) with `human_review_required = true`.
  - `min_content_tokens = 1` → prevents generic stopwords alone from triggering routing.

## 5. Clarification Strategy

Returned as `status = "NEEDS_CLARIFICATION"` with `concerns = []` whenever:
- Input is empty, whitespace-only, or rejected by text cleaning.
- Input references ambiguous multiple issues without separable clauses.
- Model confidence or top-2 margin falls below configured thresholds.
- When top-2 candidates are close (`top1 >= 0.20`, `top2 >= 0.14`, `margin < 0.08`), `build_clarification_question` explicitly asks the student to choose between those two departments.

## 6. Multi-Concern Limitations

- Clause splitting relies on surface conjunctions (`and`, `also`, `plus`, `;`) and independent scoring by a single-label baseline classifier.
- Complex multi-concern sentences that omit explicit connectors, share pronouns across clauses, or describe two issues within the *same* category (e.g., two separate hostel problems) may either fall back to `NEEDS_CLARIFICATION` or resolve as `SINGLE_CONCERN` for that single department.

## 7. Out-of-Scope & Human-Review Strategy

- **Out-of-Scope**: Creative/general requests (`write a poem`), unsupported campus IT/infrastructure topics (`WiFi`, `projector`, `canteen`, `gym`, `parking`), or zero domain-token inputs return `OUT_OF_SCOPE` with `concerns = []`.
- **Wellbeing Safety**: `WELLBEING_SUPPORT` routes to `Counselling Centre` with `human_review_required = true` and `human_confirmation_required = true`, using supportive, non-diagnostic phrasing.
- **No Auto-Ticketing**: `human_confirmation_required` is enforced as `True` by `TriageResponse` across every status.

## 8. Known Limitations

- The underlying baseline model (`209` training rows, `87.1%` synthetic) has `0` real training examples in `7` of `9` categories (`ADMINISTRATION`, `EXAMINATION`, `FINANCIAL_AID`, `HOSTEL_SUPPORT`, `LEARNING_SUPPORT`, `TRANSPORT`, `WELLBEING_SUPPORT`), so generalization to unseen real campus phrasing requires collecting real labeled tickets.
- Rule-assisted out-of-scope and clause-splitting heuristics are intended as conservative safety layers for the baseline prototype, not a final multi-label NLU architecture.

## 9. How to Run Tests

From `ai-engine/`:

```powershell
.\venv\Scripts\python.exe -m unittest tests\test_baseline.py tests\test_triage_engine.py -v
.\venv\Scripts\python.exe src\triage_engine.py --text "My scholarship is delayed and my attendance is low."
```
