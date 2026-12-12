
from fastapi import APIRouter, HTTPException

from app.schemas.concern import ConcernRequest
from app.services.ai_service import ai_service


router = APIRouter(
    prefix="/api/concerns",
    tags=["Concern Analysis"]
)


@router.post("/analyze")
def analyze_concern(payload: ConcernRequest):

    try:
        result = ai_service.analyze_concern(
            concern=payload.concern,
            clarification_answer=payload.clarification_answer
        )

        return result

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Concern analysis failed: {str(error)}"
        )
