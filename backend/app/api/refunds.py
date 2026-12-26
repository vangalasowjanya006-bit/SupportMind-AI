from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.database.session import get_db
from app.models import User
from app.schemas.operations import (
    CreateRefundRequestPayload,
    DecideRefundRequestPayload,
    RefundRequestResponse,
)
from app.services.refund_service import (
    create_refund_request,
    decide_refund_request,
    list_refund_requests,
)

router = APIRouter(prefix="/api/refund-requests", tags=["Refund Requests"])


@router.get("", response_model=list[RefundRequestResponse])
def get_refund_requests(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[RefundRequestResponse]:
    return list_refund_requests(db, user=current_user, status_filter=status_filter)


@router.post(
    "",
    response_model=RefundRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_refund_request(
    payload: CreateRefundRequestPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RefundRequestResponse:
    return create_refund_request(
        db,
        user=current_user,
        case_id=payload.case_id,
        transaction_id=payload.transaction_id,
        amount=payload.amount,
        currency=payload.currency,
        reason=payload.reason,
    )


@router.post("/{refund_request_id}/decide", response_model=RefundRequestResponse)
def decide_refund(
    refund_request_id: str,
    payload: DecideRefundRequestPayload,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> RefundRequestResponse:
    return decide_refund_request(
        db,
        refund_request_id=refund_request_id,
        decision=payload.decision,
        notes=payload.notes,
        admin_user=admin_user,
    )
