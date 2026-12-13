from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import require_roles
from app.models import ConcernCategory, Department, RoutingRule, User
from app.schemas.concern import ConcernRequest
from app.services.ai_service import ai_service

router = APIRouter(prefix="/api/concerns", tags=["Concern Analysis"])


def _apply_database_routing(result: dict, db: Session) -> dict:
    """Use active database mappings for displayed recommendations and routing."""
    recommendations = result.get("concerns") or []
    for recommendation in recommendations:
        category = db.query(ConcernCategory).filter(
            ConcernCategory.code == recommendation.get("category"),
            ConcernCategory.is_active.is_(True),
        ).first()
        if category is None:
            raise HTTPException(status_code=503, detail="A recommended support category is not configured.")
        row = (
            db.query(RoutingRule, Department)
            .join(Department, RoutingRule.department_id == Department.id)
            .filter(
                RoutingRule.category_id == category.id,
                RoutingRule.is_active.is_(True),
                Department.is_active.is_(True),
            )
            .order_by(RoutingRule.id.asc())
            .first()
        )
        if row is None:
            raise HTTPException(status_code=503, detail="A recommended support team is not available.")
        rule, department = row
        recommendation["department"] = department.name
        recommendation["department_id"] = department.id
        recommendation["priority_policy"] = rule.priority_policy
        recommendation["category_label"] = category.label
        recommendation["human_review_required"] = recommendation.get("category") == "WELLBEING_SUPPORT" or rule.priority_policy == "HUMAN_REVIEW" or result.get("human_review_required", False)
    return result


@router.post("/analyze")
def analyze_concern(
    payload: ConcernRequest,
    current_user: User = Depends(require_roles("STUDENT")),
    db: Session = Depends(get_db),
):
    """Analyze a concern without creating a ticket or diagnosing a student."""
    try:
        result = ai_service.analyze_concern(
            concern=payload.concern,
            clarification_answer=payload.clarification_answer,
        )
        return _apply_database_routing(result, db)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail="Concern analysis is temporarily unavailable.") from error
