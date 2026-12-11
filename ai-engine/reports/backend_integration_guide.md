# UniGuide AI Engine – Backend Integration Guide

This guide explains how the FastAPI backend team can import and call the UniGuide AI Engine (`ai-engine/`) directly inside the main FastAPI server without running a separate AI microservice.

> [!NOTE]
> The underlying TF-IDF + Logistic Regression classifier is an experimental baseline. Always preserve `human_confirmation_required` and `human_review_required` flags in the backend workflow—never auto-create support tickets without student confirmation.

---

## 1. AI Engine Architecture

- **`src/ai_service.py` (`UniGuideAIService`)**: Reusable singleton-friendly service class for FastAPI (`analyze_concern`, `analyze_concern_model`, `serialize_response`).
- **`src/triage_engine.py` (`UniGuideTriageEngine`)**: Orchestrates text cleaning, model inference, out-of-scope detection, multi-concern separation, confidence gating, and department mapping.
- **`src/triage_config.py` (`TriageConfig`)**: Centralizes artifact paths (`Path(__file__).resolve()`) and validation-calibrated thresholds (`min_confidence=0.28`, `min_margin=0.06`).
- **`src/confidence.py`**: Probability sanity checks and threshold evaluation.
- **`src/concern_detector.py`**: Out-of-scope rules and clause-level multi-concern separation.
- **`src/clarification.py`**: Grounded explanations and targeted follow-up questions.
- **`src/response_schema.py` (`TriageResponse`, `ConcernRecommendation`)**: Pydantic v2 validation models.
- **`src/clean_data.py`**: PII masking (`[EMAIL]`, `[PHONE]`, `[URL]`, bounded `[ID_REDACTED]`) while preserving negation and Tanglish.

---

## 2. Folder Structure (Required Runtime Files)

```text
ai-engine/
├── dataset/
│   └── mappings/
│       └── department_mapping.json     # Required configured departments
├── models/
│   ├── tfidf_vectorizer.joblib         # Required fitted TF-IDF artifact
│   └── logistic_regression.joblib      # Required fitted Logistic Regression artifact
├── src/
│   ├── __init__.py
│   ├── ai_service.py                   # Backend entry point
│   ├── triage_engine.py
│   ├── triage_config.py
│   ├── response_schema.py
│   ├── confidence.py
│   ├── concern_detector.py
│   ├── clarification.py
│   └── clean_data.py
└── requirements.txt
```

---

## 3. Dependencies

Runtime dependencies required by `UniGuideAIService` (listed in `ai-engine/requirements.txt`):
- `scikit-learn>=1.3.0` (verified with `1.7.2`)
- `joblib>=1.3.0` (verified with `1.6.0`)
- `pydantic>=2.0.0` (verified with `2.14.4`)
- `numpy>=1.24.0`
- `pandas>=2.0.0` (used by dataset scripts; optional at inference if only `ai_service` is called)

*(Note: `datasets`, `huggingface_hub`, `openpyxl`, and `requests` in `requirements.txt` are used by the offline dataset pipeline in `src/download_data.py` and `src/inspect_data.py`.)*

---

## 4. Installation Instructions

From the backend environment (or unified Render build):

```bash
pip install -r ai-engine/requirements.txt
```

For minimal inference-only installs in a separate backend venv (if dataset tools aren't needed):

```bash
pip install scikit-learn joblib pydantic numpy
```

---

## 5. Import Instructions

Because the folder name `ai-engine` contains a hyphen, add `ai-engine/` to `sys.path` (or `PYTHONPATH`) once at backend startup before importing `src.ai_service`:

```python
import sys
from pathlib import Path

AI_ENGINE_DIR = Path(__file__).resolve().parents[1] / "ai-engine"
if str(AI_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_ENGINE_DIR))

from src.ai_service import UniGuideAIService, AIServiceInitializationError
```

All internal imports inside `ai-engine/src/` support both package-relative (`from .triage_engine import ...`) and direct (`from triage_engine import ...`) resolution, and all model/mapping paths resolve relative to `__file__`, so importing works regardless of the server's current working directory.

---

## 6. Initialization Example (Load Once at Startup)

Initialize `UniGuideAIService()` **once** (e.g., module-level singleton or FastAPI `lifespan` state) so `.joblib` artifacts are loaded into memory only once:

```python
ai_service = UniGuideAIService()
```

---

## 7. Prediction Example

```python
result = ai_service.analyze_concern("My scholarship has not been credited.")
```

Sample actual output:

```json
{
  "status": "SINGLE_CONCERN",
  "concerns": [
    {
      "category": "FINANCIAL_AID",
      "department": "Scholarship Office",
      "confidence": 0.5936,
      "explanation": "Matched phrasing related to scholarship status, financial aid, or disbursement in 'My scholarship has not been credited.' (confidence 0.59, margin 0.51), pointing to Scholarship Office."
    }
  ],
  "needs_clarification": false,
  "clarification_question": null,
  "human_confirmation_required": true,
  "human_review_required": false,
  "message": "Please review and confirm the recommended department (Scholarship Office)."
}
```

---

## 8. JSON Serialization Example (Pydantic v2 / v1)

- `ai_service.analyze_concern(...)` already returns a Pydantic-validated, JSON-serializable `dict` ready for `JSONResponse` or FastAPI automatic serialization.
- If using `ai_service.analyze_concern_model(...)` (which returns a `TriageResponse` Pydantic model):
  - **Pydantic v2** (installed: `2.14.4`): `resp.model_dump()` or `resp.model_dump_json()`
  - **Pydantic v1 compatibility**: `serialize_response(resp)` in `src.ai_service` supports both `model_dump()` (v2) and `dict()` (v1).

---

## 9. Clarification Handling

When `result["status"] == "NEEDS_CLARIFICATION"`, the backend should show `result["clarification_question"]` to the student and preserve the original concern. On the follow-up turn, pass both to `analyze_concern`:

```python
result = ai_service.analyze_concern(
    concern="I have a problem with my college.",
    clarification_answer="My scholarship has not been credited.",
)
```

`UniGuideAIService` preserves the original `concern`, combines non-empty `clarification_answer` text safely (`f"{concern.strip()} {clarification_answer.strip()}"`), and re-runs the triage pipeline. If `clarification_answer` is blank or `None`, it analyzes the original `concern` unchanged.

---

## 10. Error Handling

- **Invalid input types** (e.g., `None`, `int`, `list`, `dict`, empty/whitespace strings): `analyze_concern` never crashes; it safely returns a schema-validated `NEEDS_CLARIFICATION` dictionary with `human_confirmation_required=True` and `human_review_required=True`.
- **Initialization failures** (missing `.joblib` files, unreadable `department_mapping.json`, version mismatch): `UniGuideAIService.__init__` raises `AIServiceInitializationError` chained (`from exc`) with the exact artifact paths and underlying exception so developers see the root cause immediately during startup.

---

## 11. FastAPI Usage Example (Documentation Only)

> [!NOTE]
> Example snippet for the backend developer's existing FastAPI server—do not run a second FastAPI server.

```python
from contextlib import asynccontextmanager
from pathlib import Path
import sys
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

AI_ENGINE_DIR = Path(__file__).resolve().parents[1] / "ai-engine"
if str(AI_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_ENGINE_DIR))

from src.ai_service import AIServiceInitializationError, UniGuideAIService


class ConcernRequest(BaseModel):
    concern: str
    clarification_answer: Optional[str] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.ai_service = UniGuideAIService()
    except AIServiceInitializationError as exc:
        raise RuntimeError(f"AI Engine failed to load: {exc}") from exc
    yield


app = FastAPI(lifespan=lifespan)


@app.post("/api/ai/triage")
def triage_student_concern(payload: ConcernRequest):
    service: UniGuideAIService = app.state.ai_service
    if service is None:
        raise HTTPException(status_code=503, detail="AI service unavailable")
    # Returns JSON-serializable dict; backend must wait for student confirmation before DB ticket creation
    return service.analyze_concern(
        concern=payload.concern,
        clarification_answer=payload.clarification_answer,
    )
```

---

## 12. Deployment Considerations for Render

1. **Include `.joblib` artifacts in deployment**: Ensure `ai-engine/models/tfidf_vectorizer.joblib` and `ai-engine/models/logistic_regression.joblib` (plus `ai-engine/dataset/mappings/department_mapping.json`) are present in the Render build/container (note that `ai-engine/.gitignore` ignores `*.joblib` by default—coordinate with the team before committing model binaries or pulling them during build).
2. **Pin `scikit-learn` major/minor compatibility**: Artifacts were saved with `scikit-learn==1.7.2` and `joblib==1.6.0`. Match the `scikit-learn` version in Render's `requirements.txt` to avoid `InconsistentVersionWarning` or unpickling errors.
3. **Cold starts & memory**: Both `.joblib` artifacts are small (under ~100 KB total), so `UniGuideAIService()` loads quickly and uses minimal RAM inside a single Render web service worker.
4. **No auto-ticketing**: Backend endpoints must treat AI output as an advisory draft requiring explicit student confirmation in the React UI before persisting tickets to PostgreSQL.
