from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.operations import NotificationResponse
from app.services.notification_service import (
    list_user_notifications,
    mark_all_read,
    mark_notification_read,
)

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=list[NotificationResponse])
def get_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[NotificationResponse]:
    items = list_user_notifications(db, current_user.user_id)
    return [
        NotificationResponse(
            notification_id=n.notification_id,
            case_id=n.case_id,
            title=n.title,
            message=n.message,
            notification_type=n.notification_type,
            is_read=n.is_read,
            created_at=n.created_at.isoformat() if n.created_at else None,
        )
        for n in items
    ]


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def read_notification(
    notification_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NotificationResponse:
    n = mark_notification_read(
        db, notification_id=notification_id, user_id=current_user.user_id
    )
    return NotificationResponse(
        notification_id=n.notification_id,
        case_id=n.case_id,
        title=n.title,
        message=n.message,
        notification_type=n.notification_type,
        is_read=n.is_read,
        created_at=n.created_at.isoformat() if n.created_at else None,
    )


@router.post("/read-all")
def read_all(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    updated = mark_all_read(db, user_id=current_user.user_id)
    return {"updated": updated}
