from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.approval import ApprovalDecisionRequest, ApprovalResponse
from app.services.approval_service import decide_approval, list_approval_items

router = APIRouter(prefix="/api/approvals", tags=["Approvals"])


@router.get("", response_model=list[ApprovalResponse])
def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[ApprovalResponse]:
    return list_approval_items(db, status_filter=status_filter)


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
def approve_action(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> ApprovalResponse:
    return decide_approval(
        db,
        approval_id=approval_id,
        decision="approve",
        comments=payload.comments,
        reviewer=admin_user,
    )


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
def reject_action(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> ApprovalResponse:
    return decide_approval(
        db,
        approval_id=approval_id,
        decision="reject",
        comments=payload.comments,
        reviewer=admin_user,
    )
