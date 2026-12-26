from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.operations import (
    AiRecommendationResponse,
    ReviewRecommendationPayload,
)
from app.services.recommendation_service import (
    list_recommendations,
    review_recommendation,
)

router = APIRouter(prefix="/api/recommendations", tags=["AI Recommendations"])


@router.get("", response_model=list[AiRecommendationResponse])
def get_recommendations(
    status_filter: str | None = Query(default=None, alias="status"),
    case_id: str | None = Query(default=None),
    data_source: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[AiRecommendationResponse]:
    return list_recommendations(
        db, status_filter=status_filter, case_id=case_id, data_source=data_source
    )


@router.post("/{recommendation_id}/review", response_model=AiRecommendationResponse)
def post_review_recommendation(
    recommendation_id: str,
    payload: ReviewRecommendationPayload,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> AiRecommendationResponse:
    return review_recommendation(
        db,
        recommendation_id=recommendation_id,
        status=payload.status,
        notes=payload.notes,
        admin_user=admin_user,
    )
