import json
import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models import AuditEvent, User
from app.schemas.operations import AuditHistoryPage

router = APIRouter(prefix="/api/audit-events", tags=["Audit History"])


@router.get("", response_model=AuditHistoryPage)
def list_audit_events(
    search: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AuditHistoryPage:
    stmt = select(AuditEvent)
    count_stmt = select(func.count(AuditEvent.id))

    if event_type:
        stmt = stmt.where(AuditEvent.event_type == event_type)
        count_stmt = count_stmt.where(AuditEvent.event_type == event_type)
    if search and search.strip():
        pat = f"%{search.strip()}%"
        cond = or_(
            AuditEvent.actor.ilike(pat),
            AuditEvent.case_id.ilike(pat),
            AuditEvent.event_type.ilike(pat),
            AuditEvent.details_json.ilike(pat),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = int(db.scalar(count_stmt) or 0)
    total_pages = max(1, math.ceil(total / page_size)) if total else 1
    safe_page = min(max(page, 1), total_pages)
    rows = list(
        db.scalars(
            stmt.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
            .offset((safe_page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    items = []
    for ev in rows:
        try:
            details = json.loads(ev.details_json) if ev.details_json else {}
        except (json.JSONDecodeError, TypeError):
            details = {}
        items.append(
            {
                "id": ev.id,
                "case_id": ev.case_id,
                "actor": ev.actor,
                "actor_role": ev.actor_role,
                "event_type": ev.event_type,
                "details": details,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }
        )
    return AuditHistoryPage(
        items=items,
        total_count=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
    )
