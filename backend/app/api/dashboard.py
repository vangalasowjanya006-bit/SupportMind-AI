from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.dashboard import DashboardMetricsResponse
from app.services.dashboard_service import get_dashboard_metrics

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/metrics", response_model=DashboardMetricsResponse)
def dashboard_metrics(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> DashboardMetricsResponse:
    return get_dashboard_metrics(db)
