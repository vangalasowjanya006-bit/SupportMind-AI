from datetime import datetime, timezone
import json
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models import Approval, User
from app.repositories.approval_repo import get_approval_by_id, list_approvals
from app.repositories.customer_repo import get_customer_by_id
from app.repositories.support_repo import (
    add_audit_event,
    add_message,
    add_workflow_event,
    get_support_case,
)
from app.schemas.approval import ApprovalResponse
from app.services.support_service import _execute_simulated_action


def _safe_json(raw: str | None, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


def _approval_to_response(db: Session, approval: Approval) -> ApprovalResponse:
    case = get_support_case(db, approval.case_id)
    customer = get_customer_by_id(db, case.customer_id) if case else None
    policy_sources = _safe_json(case.policy_sources_json, []) if case else []
    return ApprovalResponse(
        approval_id=approval.approval_id,
        case_id=approval.case_id,
        customer_id=case.customer_id if case else None,
        customer_name=customer.name if customer else None,
        case_title=case.title if case else None,
        case_message=case.message if case else None,
        issue_category=case.issue_category if case else None,
        action_type=approval.action_type,
        proposed_amount=float(approval.proposed_amount) if approval.proposed_amount is not None else None,
        evidence=_safe_json(approval.evidence_json, {}),
        policy_summary=approval.policy_summary,
        policy_sources=policy_sources,
        status=approval.status,
        reviewer=approval.reviewer,
        reviewer_id=approval.reviewer_id,
        reviewer_comments=approval.reviewer_comments,
        simulated_mode=get_settings().simulated_execution_mode,
        created_at=approval.created_at.isoformat() if approval.created_at else None,
        decided_at=approval.decided_at.isoformat() if approval.decided_at else None,
    )


def list_approval_items(
    db: Session, *, status_filter: str | None = None
) -> list[ApprovalResponse]:
    items = list_approvals(db, status_filter=status_filter)
    return [_approval_to_response(db, a) for a in items]


def decide_approval(
    db: Session,
    *,
    approval_id: str,
    decision: str,  # "approve" | "reject"
    comments: str,
    reviewer: User,
) -> ApprovalResponse:
    approval = get_approval_by_id(db, approval_id)
    if approval is None:
        raise NotFoundError(f"Approval '{approval_id}' not found.")
    if approval.status != "pending":
        raise ConflictError(f"Approval '{approval_id}' has already been {approval.status}.")

    case = get_support_case(db, approval.case_id)
    if case is None:
        raise NotFoundError(f"Linked support case '{approval.case_id}' not found.")

    now = datetime.now(timezone.utc)
    approval.reviewer = reviewer.email
    approval.reviewer_id = reviewer.user_id
    approval.reviewer_comments = comments.strip()
    approval.decided_at = now

    if decision == "approve":
        approval.status = "approved"
        execution = _execute_simulated_action(
            db,
            case=case,
            action_type=approval.action_type,
            amount=float(approval.proposed_amount) if approval.proposed_amount is not None else None,
            details={
                "approval_id": approval.approval_id,
                "reviewer": reviewer.email,
                "reviewer_comments": comments.strip(),
            },
            executed_by=reviewer.email,
        )
        case.status = "resolved"
        add_workflow_event(
            db,
            case_id=case.case_id,
            stage="human_approval",
            status="approved",
            summary=f"Approved by {reviewer.email}. Simulated action '{execution.action_id}' executed and verified.",
            details={"approval_id": approval.approval_id, "action_id": execution.action_id},
        )
        add_audit_event(
            db,
            case_id=case.case_id,
            actor=reviewer.email,
            actor_role=reviewer.role,
            event_type="approval_approved",
            details={
                "approval_id": approval.approval_id,
                "action_id": execution.action_id,
                "action_type": approval.action_type,
                "amount": float(approval.proposed_amount) if approval.proposed_amount is not None else None,
                "comments": comments.strip(),
                "execution_mode": "simulated",
            },
        )
        if case.conversation_id:
            amt_str = (
                f" for **${float(approval.proposed_amount):.2f}**"
                if approval.proposed_amount is not None
                else ""
            )
            add_message(
                db,
                message_id=f"MSG-{uuid4().hex[:10].upper()}",
                conversation_id=case.conversation_id,
                case_id=case.case_id,
                sender_role="assistant",
                content=(
                    f"Good news — a support manager approved the requested action{amt_str} "
                    f"(Approval ID: `{approval.approval_id}`). "
                    f"Reviewer note: {comments.strip()}\n\n"
                    f"*Note: This execution is simulated for demonstration and does not initiate a real bank transfer.*"
                ),
            )
    else:
        approval.status = "rejected"
        case.status = "approval_rejected"
        add_workflow_event(
            db,
            case_id=case.case_id,
            stage="human_approval",
            status="rejected",
            summary=f"Rejected by {reviewer.email}.",
            details={"approval_id": approval.approval_id, "comments": comments.strip()},
        )
        add_audit_event(
            db,
            case_id=case.case_id,
            actor=reviewer.email,
            actor_role=reviewer.role,
            event_type="approval_rejected",
            details={
                "approval_id": approval.approval_id,
                "action_type": approval.action_type,
                "comments": comments.strip(),
            },
        )
        if case.conversation_id:
            add_message(
                db,
                message_id=f"MSG-{uuid4().hex[:10].upper()}",
                conversation_id=case.conversation_id,
                case_id=case.case_id,
                sender_role="assistant",
                content=(
                    f"A support manager reviewed and rejected the proposed action "
                    f"(Approval ID: `{approval.approval_id}`). "
                    f"Reviewer note: {comments.strip()}. "
                    f"Please reply here if you would like to provide additional evidence."
                ),
            )

    db.commit()
    return _approval_to_response(db, approval)
