"""Real persisted notifications for customers and admins."""

from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import Notification, User


def create_notification(
    db: Session,
    *,
    user_id: str,
    customer_id: str | None = None,
    case_id: str | None = None,
    title: str,
    message: str,
    notification_type: str = "info",
) -> Notification:
    note = Notification(
        notification_id=f"NTF-{uuid4().hex[:10].upper()}",
        user_id=user_id,
        customer_id=customer_id,
        case_id=case_id,
        title=title[:255],
        message=message,
        notification_type=notification_type,
        is_read=False,
    )
    db.add(note)
    db.flush()
    return note


def notify_customer_by_id(
    db: Session,
    *,
    customer_id: str,
    case_id: str | None,
    title: str,
    message: str,
    notification_type: str = "info",
) -> None:
    user = db.scalar(select(User).where(User.customer_id == customer_id))
    if user is not None:
        create_notification(
            db,
            user_id=user.user_id,
            customer_id=customer_id,
            case_id=case_id,
            title=title,
            message=message,
            notification_type=notification_type,
        )


def list_user_notifications(db: Session, user_id: str, limit: int = 50) -> list[Notification]:
    stmt = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def count_unread_notifications(db: Session, user_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )


def mark_notification_read(db: Session, *, notification_id: str, user_id: str) -> Notification:
    note = db.scalar(
        select(Notification).where(
            Notification.notification_id == notification_id,
            Notification.user_id == user_id,
        )
    )
    if note is None:
        raise NotFoundError("Notification not found.")
    note.is_read = True
    db.commit()
    return note


def mark_all_read(db: Session, *, user_id: str) -> int:
    res = db.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return int(res.rowcount or 0)
