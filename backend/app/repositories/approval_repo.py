import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Approval


def create_approval(
    db: Session,
    *,
    approval_id: str,
    case_id: str,
    action_type: str,
    proposed_amount: float | None = None,
    evidence: dict | None = None,
    policy_summary: str | None = None,
) -> Approval:
    approval = Approval(
        approval_id=approval_id,
        case_id=case_id,
        action_type=action_type,
        proposed_amount=proposed_amount,
        evidence_json=json.dumps(evidence or {}, sort_keys=True),
        policy_summary=policy_summary,
        status="pending",
    )
    db.add(approval)
    db.flush()
    return approval


def get_approval_by_id(db: Session, approval_id: str) -> Approval | None:
    return db.scalar(select(Approval).where(Approval.approval_id == approval_id))


def get_pending_approval_for_case(db: Session, case_id: str) -> Approval | None:
    return db.scalar(
        select(Approval).where(
            Approval.case_id == case_id,
            Approval.status == "pending",
        )
    )


def list_approvals(
    db: Session,
    *,
    status_filter: str | None = None,
    limit: int = 100,
) -> list[Approval]:
    stmt = select(Approval)
    if status_filter:
        stmt = stmt.where(Approval.status == status_filter)
    stmt = stmt.order_by(Approval.created_at.desc(), Approval.id.desc()).limit(limit)
    return list(db.scalars(stmt).all())


def list_approvals_for_case(db: Session, case_id: str) -> list[Approval]:
    stmt = (
        select(Approval)
        .where(Approval.case_id == case_id)
        .order_by(Approval.created_at.desc(), Approval.id.desc())
    )
    return list(db.scalars(stmt).all())


def count_pending_approvals(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(Approval.id)).where(Approval.status == "pending")
        )
        or 0
    )
