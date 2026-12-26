"""Refund Request management with deterministic eligibility validation and idempotent execution."""

from datetime import datetime, timezone
from decimal import Decimal
import json
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.models import (
    ActionExecution,
    Customer,
    RefundRequest,
    SupportCase,
    Transaction,
    User,
)
from app.repositories.customer_repo import get_customer_by_id
from app.repositories.support_repo import (
    add_audit_event,
    add_message,
    get_action_by_idempotency_key,
    get_support_case,
)
from app.schemas.operations import RefundRequestResponse
from app.services.notification_service import notify_customer_by_id
from app.services.payment_service import require_payment_provider_if_live


def _to_response(db: Session, rr: RefundRequest) -> RefundRequestResponse:
    cust = get_customer_by_id(db, rr.customer_id)
    return RefundRequestResponse(
        refund_request_id=rr.refund_request_id,
        case_id=rr.case_id,
        customer_id=rr.customer_id,
        customer_name=cust.name if cust else rr.customer_id,
        transaction_id=rr.transaction_id,
        amount=float(rr.amount),
        currency=rr.currency,
        reason=rr.reason,
        eligibility_status=rr.eligibility_status,
        status=rr.status,
        execution_mode=rr.execution_mode,
        requested_by=rr.requested_by,
        reviewed_by=rr.reviewed_by,
        review_notes=rr.review_notes,
        provider_refund_id=rr.provider_refund_id,
        created_at=rr.created_at.isoformat() if rr.created_at else None,
        updated_at=rr.updated_at.isoformat() if rr.updated_at else None,
        decided_at=rr.decided_at.isoformat() if rr.decided_at else None,
    )


def create_refund_request(
    db: Session,
    *,
    user: User,
    case_id: str,
    transaction_id: str | None,
    amount: float,
    currency: str,
    reason: str,
) -> RefundRequestResponse:
    settings = get_settings()
    case = get_support_case(db, case_id)
    if case is None:
        raise NotFoundError(f"Support case '{case_id}' not found.")
    if user.role == "customer" and case.customer_id != user.customer_id:
        raise ForbiddenError("You do not have access to this support case.")

    # Determine deterministic eligibility status
    eligibility = "needs_review"
    if transaction_id:
        tx = db.scalar(
            select(Transaction).where(Transaction.transaction_id == transaction_id)
        )
        if tx is None:
            raise NotFoundError(f"Transaction '{transaction_id}' not found.")
        customer = db.scalar(select(Customer).where(Customer.id == tx.customer_db_id))
        if customer and customer.customer_id != case.customer_id:
            raise ForbiddenError("Transaction does not belong to this case's customer.")
        remaining = float(tx.amount) - float(tx.refunded_amount or 0)
        if tx.status.lower() not in {"completed", "successful", "partially_refunded"}:
            eligibility = "ineligible_status"
        elif amount > remaining:
            eligibility = "exceeds_refundable_balance"
        elif amount > settings.auto_refund_max_amount:
            eligibility = "requires_approval_threshold"
        else:
            eligibility = "eligible_pending_review"
    else:
        eligibility = "missing_transaction_evidence"

    # Prevent duplicate pending refund request for same case & transaction
    existing_pending = db.scalar(
        select(RefundRequest).where(
            RefundRequest.case_id == case.case_id,
            RefundRequest.status == "pending",
        )
    )
    if existing_pending is not None:
        raise ConflictError(
            f"A pending refund request ({existing_pending.refund_request_id}) already exists for this case."
        )

    rr = RefundRequest(
        refund_request_id=f"RFR-{uuid4().hex[:10].upper()}",
        case_id=case.case_id,
        customer_id=case.customer_id,
        transaction_id=transaction_id,
        amount=Decimal(f"{amount:.2f}"),
        currency=currency.upper(),
        reason=reason.strip(),
        eligibility_status=eligibility,
        status="pending",
        execution_mode="simulated" if settings.simulated_execution_mode else "provider",
        requested_by=user.email,
    )
    db.add(rr)
    case.status = "awaiting_approval"
    case.refund_amount = Decimal(f"{amount:.2f}")
    case.requires_approval = True

    add_audit_event(
        db,
        case_id=case.case_id,
        actor=user.email,
        actor_role=user.role,
        event_type="refund_request_created",
        details={
            "refund_request_id": rr.refund_request_id,
            "transaction_id": transaction_id,
            "amount": amount,
            "eligibility_status": eligibility,
        },
    )
    db.commit()
    return _to_response(db, rr)


def list_refund_requests(
    db: Session, *, user: User, status_filter: str | None = None
) -> list[RefundRequestResponse]:
    stmt = select(RefundRequest)
    if user.role == "customer":
        if not user.customer_id:
            return []
        stmt = stmt.where(RefundRequest.customer_id == user.customer_id)
    if status_filter:
        stmt = stmt.where(RefundRequest.status == status_filter)
    stmt = stmt.order_by(RefundRequest.created_at.desc(), RefundRequest.id.desc())
    return [_to_response(db, rr) for rr in db.scalars(stmt).all()]


def decide_refund_request(
    db: Session,
    *,
    refund_request_id: str,
    decision: str,
    notes: str,
    admin_user: User,
) -> RefundRequestResponse:
    rr = db.scalar(
        select(RefundRequest).where(
            RefundRequest.refund_request_id == refund_request_id
        )
    )
    if rr is None:
        raise NotFoundError(f"Refund request '{refund_request_id}' not found.")
    if rr.status not in {"pending", "waiting_for_info"}:
        raise ConflictError(f"Refund request '{refund_request_id}' has already been {rr.status}.")

    case = get_support_case(db, rr.case_id)
    if case is None:
        raise NotFoundError(f"Linked case '{rr.case_id}' not found.")

    clean_notes = notes.strip()
    if decision == "reject" and not clean_notes:
        raise ValidationAppError("A rejection reason is required.")

    now = datetime.now(timezone.utc)
    rr.reviewed_by = admin_user.email
    rr.review_notes = clean_notes
    rr.decided_at = now

    if decision == "approve":
        require_payment_provider_if_live()
        settings = get_settings()
        idempotency_key = f"refund_request:{rr.refund_request_id}"
        existing_exec = get_action_by_idempotency_key(db, idempotency_key)
        if existing_exec is not None:
            raise ConflictError("Refund execution was already recorded for this request.")

        exec_mode = "simulated" if settings.simulated_execution_mode else "provider"
        execution = ActionExecution(
            action_id=f"ACT-{uuid4().hex[:10].upper()}",
            case_id=case.case_id,
            action_type="refund",
            amount=rr.amount,
            execution_mode=exec_mode,
            status="completed",
            idempotency_key=idempotency_key,
            result_json=json.dumps(
                {
                    "refund_request_id": rr.refund_request_id,
                    "transaction_id": rr.transaction_id,
                    "mode": exec_mode,
                    "financial_transfer": False if exec_mode == "simulated" else True,
                },
                sort_keys=True,
            ),
            verified=True,
            executed_by=admin_user.email,
        )
        db.add(execution)

        # Update linked transaction refunded_amount if present
        if rr.transaction_id:
            tx = db.scalar(
                select(Transaction).where(Transaction.transaction_id == rr.transaction_id)
            )
            if tx:
                new_refunded = min(
                    float(tx.amount),
                    float(tx.refunded_amount or 0) + float(rr.amount),
                )
                tx.refunded_amount = Decimal(f"{new_refunded:.2f}")
                tx.status = (
                    "refunded"
                    if new_refunded >= float(tx.amount)
                    else "partially_refunded"
                )

        rr.status = "simulated" if exec_mode == "simulated" else "refunded"
        rr.execution_mode = exec_mode
        case.status = "resolved"
        case.admin_decision = "approved"
        case.resolution_note = clean_notes
        case.resolved_at = now

        msg_text = (
            f"Your refund request {rr.refund_request_id} for {rr.currency} {float(rr.amount):.2f} "
            f"was approved by {admin_user.full_name}. Note: {clean_notes}"
        )
        if exec_mode == "simulated":
            msg_text += " (Simulated execution — no real bank transfer occurred.)"
        if case.conversation_id:
            add_message(
                db,
                message_id=f"MSG-{uuid4().hex[:10].upper()}",
                conversation_id=case.conversation_id,
                case_id=case.case_id,
                sender_role="admin",
                content=msg_text,
                metadata={"sender_name": admin_user.full_name},
            )
        notify_customer_by_id(
            db,
            customer_id=rr.customer_id,
            case_id=case.case_id,
            title="Refund Request Approved",
            message=msg_text,
            notification_type="success",
        )
        add_audit_event(
            db,
            case_id=case.case_id,
            actor=admin_user.email,
            actor_role=admin_user.role,
            event_type="refund_request_approved",
            details={
                "refund_request_id": rr.refund_request_id,
                "action_id": execution.action_id,
                "amount": float(rr.amount),
                "execution_mode": exec_mode,
            },
        )
    elif decision == "reject":
        rr.status = "rejected"
        case.status = "resolved"
        case.admin_decision = "rejected"
        case.resolution_note = clean_notes
        case.resolved_at = now

        msg_text = (
            f"Your refund request {rr.refund_request_id} for {rr.currency} {float(rr.amount):.2f} "
            f"was rejected. Reason: {clean_notes}"
        )
        if case.conversation_id:
            add_message(
                db,
                message_id=f"MSG-{uuid4().hex[:10].upper()}",
                conversation_id=case.conversation_id,
                case_id=case.case_id,
                sender_role="admin",
                content=msg_text,
                metadata={"sender_name": admin_user.full_name},
            )
        notify_customer_by_id(
            db,
            customer_id=rr.customer_id,
            case_id=case.case_id,
            title="Refund Request Rejected",
            message=msg_text,
            notification_type="warning",
        )
        add_audit_event(
            db,
            case_id=case.case_id,
            actor=admin_user.email,
            actor_role=admin_user.role,
            event_type="refund_request_rejected",
            details={"refund_request_id": rr.refund_request_id, "reason": clean_notes},
        )
    else:
        rr.status = "waiting_for_info"
        case.status = "waiting_for_customer"
        case.admin_decision = "request_more_information"
        msg_text = (
            f"More information is needed for refund request {rr.refund_request_id}: {clean_notes}"
        )
        if case.conversation_id:
            add_message(
                db,
                message_id=f"MSG-{uuid4().hex[:10].upper()}",
                conversation_id=case.conversation_id,
                case_id=case.case_id,
                sender_role="admin",
                content=msg_text,
                metadata={"sender_name": admin_user.full_name},
            )
        notify_customer_by_id(
            db,
            customer_id=rr.customer_id,
            case_id=case.case_id,
            title="More Information Requested",
            message=msg_text,
            notification_type="info",
        )
        add_audit_event(
            db,
            case_id=case.case_id,
            actor=admin_user.email,
            actor_role=admin_user.role,
            event_type="refund_request_info_requested",
            details={"refund_request_id": rr.refund_request_id, "notes": clean_notes},
        )

    db.commit()
    return _to_response(db, rr)
