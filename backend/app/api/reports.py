from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.dashboard import ReportsOverviewResponse
from app.services.dashboard_service import get_reports_overview

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/overview", response_model=ReportsOverviewResponse)
def reports_overview(
    range_key: str = Query(default="all", alias="range"),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> ReportsOverviewResponse:
    now = datetime.now(timezone.utc)
    start_dt: datetime | None = None
    end_dt: datetime | None = None
    label = "All Time"

    if start_date or end_date:
        if start_date:
            try:
                start_dt = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
            except ValueError:
                start_dt = None
        if end_date:
            try:
                end_dt = datetime.fromisoformat(end_date).replace(
                    hour=23, minute=59, second=59, tzinfo=timezone.utc
                )
            except ValueError:
                end_dt = None
        label = f"{start_date or 'Beginning'} to {end_date or 'Today'}"
    elif range_key == "7d":
        start_dt = now - timedelta(days=7)
        end_dt = now
        label = "Last 7 Days"
    elif range_key == "30d":
        start_dt = now - timedelta(days=30)
        end_dt = now
        label = "Last 30 Days"
    elif range_key == "90d":
        start_dt = now - timedelta(days=90)
        end_dt = now
        label = "Last 90 Days"

    return get_reports_overview(
        db,
        start_date=start_dt,
        end_date=end_dt,
        period_label=label,
    )


@router.get("/public-dataset")
def public_dataset_overview(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    from collections import Counter
    from sqlalchemy import select
    from app.models import PublicComplaint

    rows = list(
        db.scalars(select(PublicComplaint).order_by(PublicComplaint.id.desc()).limit(200)).all()
    )
    cats = Counter(r.product_category for r in rows)
    first = rows[0] if rows else None
    return {
        "total_records": len(rows),
        "dataset_name": first.dataset_name if first else "Bitext Customer Support Dataset",
        "publisher": first.publisher if first else "Bitext (via Hugging Face Hub)",
        "source_url": first.source_url if first else "https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset",
        "license": first.license if first else "CDLA-Sharing-1.0",
        "by_category": [{"category": k, "count": v} for k, v in cats.most_common()],
        "samples": [
            {
                "source_record_id": r.source_record_id,
                "product_category": r.product_category,
                "sub_issue": r.sub_issue,
                "complaint_text": r.complaint_text[:260],
                "company_response": r.company_response,
                "submitted_date": r.submitted_date,
                "data_source": r.data_source,
            }
            for r in rows[:10]
        ],
    }
