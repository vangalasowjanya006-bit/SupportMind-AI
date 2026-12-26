from datetime import datetime, timezone
import json
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.graph import build_support_graph
from app.core.config import get_settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.models import ActionExecution, AiRecommendation, Loan, LoanRepayment, SupportCase, User
from app.repositories.approval_repo import (
    create_approval,
    get_pending_approval_for_case,
    list_approvals_for_case,
)
from app.repositories.customer_repo import (
    get_customer_by_id,
    get_transactions_by_customer_id,
)
from app.repositories.support_repo import (
    add_audit_event,
    add_message,
    add_workflow_event,
    create_conversation,
    create_support_case,
    get_action_by_idempotency_key,
    get_conversation,
    get_support_case,
    list_action_executions_for_case,
    list_audit_events_for_case,
    list_cases_for_conversation,
    list_conversations,
    list_messages_for_conversation,
    list_support_cases,
    list_workflow_events,
)
from app.repositories.user_repo import get_user_by_id, list_admin_users
from app.services.assistant_context import maybe_compose_case_aware_reply
from app.services.notification_service import notify_customer_by_id
from app.services.recommendation_service import (
    _classify_domain,
    build_facts_and_claims,
    create_ai_recommendation,
    filter_relevant_policies,
    filter_relevant_transactions,
)
from app.schemas.support import (
    ActionExecutionSummary,
    AgentUserResponse,
    AiSuggestionResponse,
    ApprovalSummaryInCase,
    AssistantChatResponse,
    AuditEventResponse,
    CaseDetailResponse,
    CaseListItemResponse,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    MessageResponse,
    PolicySourceRef,
    SupportSubmitResponse,
    WorkflowEventResponse,
)


def _safe_json_loads(raw: str | None, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


def _execute_simulated_action(
    db: Session,
    *,
    case: SupportCase,
    action_type: str,
    amount: float | None,
    details: dict,
    executed_by: str,
) -> ActionExecution:
    idempotency_key = f"{case.case_id}:{action_type}"
    existing = get_action_by_idempotency_key(db, idempotency_key)
    if existing is not None:
        return existing

    execution = ActionExecution(
        action_id=f"ACT-{uuid4().hex[:10].upper()}",
        case_id=case.case_id,
        action_type=action_type,
        amount=amount,
        execution_mode="simulated",
        status="completed",
        idempotency_key=idempotency_key,
        result_json=json.dumps(
            {
                **details,
                "mode": "simulated",
                "financial_transfer": False,
                "verified": True,
            },
            sort_keys=True,
        ),
        verified=True,
        executed_by=executed_by,
    )
    db.add(execution)
    db.flush()
    return execution


def _to_policy_refs(policies: list[dict]) -> list[PolicySourceRef]:
    refs: list[PolicySourceRef] = []
    for p in policies:
        refs.append(
            PolicySourceRef(
                document_id=str(p.get("document_id", "")),
                chunk_id=p.get("chunk_id"),
                title=str(p.get("title", "Company Policy")),
                category=p.get("category"),
                section=p.get("section"),
                snippet=str(p.get("snippet") or p.get("content", ""))[:320],
                score=float(p.get("score", 0.0)),
            )
        )
    return refs


def _resolve_agent_name(db: Session, cache: dict[str, str], user_id: str | None) -> str | None:
    if not user_id:
        return None
    if user_id not in cache:
        agent = get_user_by_id(db, user_id)
        cache[user_id] = agent.full_name if agent else user_id
    return cache[user_id]


def list_available_agents(db: Session) -> list[AgentUserResponse]:
    return [
        AgentUserResponse(
            user_id=u.user_id,
            email=u.email,
            full_name=u.full_name,
        )
        for u in list_admin_users(db)
    ]


def assistant_chat(
    db: Session,
    *,
    user: User,
    message: str,
    conversation_id: str | None = None,
) -> AssistantChatResponse:
    """Run the real AI Assistant (LangGraph + RAG + Gemini/Groq) WITHOUT auto-creating a support case.

    Preserves conversation history and lets the customer explicitly convert the conversation
    into a formal support case when needed.
    """
    target_customer_id = user.customer_id or user.user_id

    if conversation_id:
        conversation = get_conversation(db, conversation_id)
        if conversation is None:
            raise NotFoundError(f"Conversation '{conversation_id}' not found.")
        if user.role == "customer" and conversation.customer_id != target_customer_id:
            raise ForbiddenError("You do not have access to this conversation.")
        target_customer_id = conversation.customer_id
    else:
        conversation = create_conversation(
            db,
            conversation_id=f"CONV-{uuid4().hex[:10].upper()}",
            customer_id=target_customer_id,
            title=message[:60].strip() or "AI Assistant Session",
        )

    prior_messages = list_messages_for_conversation(db, conversation.conversation_id)
    history = [{"sender_role": m.sender_role, "content": m.content} for m in prior_messages]
    prev_context = _safe_json_loads(conversation.context_json, {})

    linked_cases = list_cases_for_conversation(db, conversation.conversation_id)
    linked_case_id = linked_cases[0].case_id if linked_cases else None

    add_message(
        db,
        message_id=f"MSG-{uuid4().hex[:10].upper()}",
        conversation_id=conversation.conversation_id,
        case_id=linked_case_id,
        sender_role="customer",
        content=message,
    )

    # Check live customer-specific support cases, statuses, admin decisions & verified refunds first
    case_aware = maybe_compose_case_aware_reply(
        db,
        customer_id=target_customer_id,
        message=message,
        prev_case_id=linked_case_id or prev_context.get("last_case_id"),
    )
    if case_aware is not None:
        assistant_text = case_aware["reply"]
        matched_case_id = case_aware["linked_case_id"] or linked_case_id
        suggested_actions = case_aware["suggested_actions"]
        issue_cat = case_aware["issue_category"]

        add_message(
            db,
            message_id=f"MSG-{uuid4().hex[:10].upper()}",
            conversation_id=conversation.conversation_id,
            case_id=matched_case_id,
            sender_role="assistant",
            content=assistant_text,
            metadata={
                "mode": "assistant_case_aware",
                "issue_category": issue_cat,
                "suggested_actions": suggested_actions,
            },
        )
        conversation.context_json = json.dumps(
            {
                "intent": "case_status_inquiry",
                "issue_category": issue_cat,
                "last_action": "case_update",
                "last_case_id": matched_case_id,
            },
            sort_keys=True,
        )
        conversation.updated_at = datetime.now(timezone.utc)
        db.commit()
        return AssistantChatResponse(
            conversation_id=conversation.conversation_id,
            customer_id=target_customer_id,
            issue_category=issue_cat,
            intent="case_status_inquiry",
            suggested_action="case_update",
            requires_approval=False,
            assistant_message=assistant_text,
            suggested_actions=suggested_actions,
            policy_sources=[],
            investigation_summary=None,
            provider_status="ok",
            linked_case_id=matched_case_id,
            simulated_mode=get_settings().simulated_execution_mode,
        )

    graph = build_support_graph(db)
    result = graph.invoke(
        {
            "customer_id": target_customer_id,
            "conversation_id": conversation.conversation_id,
            "message": message,
            "conversation_history": history,
            "previous_context": prev_context,
            "workflow_events": [],
        }
    )

    policy_refs = _to_policy_refs(result.get("policies", []))
    assistant_text = result.get("final_response", "How can I assist you further?")
    # Clarify that AI assistant responses do NOT automatically execute refunds or close tickets
    suggested_action = result.get("action")
    if suggested_action == "refund" and not linked_case_id:
        assistant_text = (
            assistant_text.replace(
                "has been processed automatically",
                "may qualify under our Refund Policy — click **Convert to Support Case** to submit it for official review and execution",
            ).replace(
                "I have submitted it to our Approval Queue.",
                "To submit this for official manager approval, click **Convert to Support Case** above so a formal ticket is created.",
            )
        )
    suggested_actions = result.get("suggested_actions", [])

    add_message(
        db,
        message_id=f"MSG-{uuid4().hex[:10].upper()}",
        conversation_id=conversation.conversation_id,
        case_id=linked_case_id,
        sender_role="assistant",
        content=assistant_text,
        metadata={
            "mode": "assistant",
            "issue_category": result.get("issue_category"),
            "suggested_action": suggested_action,
            "requires_approval": bool(result.get("requires_approval", False)),
            "suggested_actions": suggested_actions,
            "policy_sources": [p.model_dump() for p in policy_refs],
            "investigation_summary": result.get("investigation_summary"),
            "simulated_mode": get_settings().simulated_execution_mode,
        },
    )

    conversation.context_json = json.dumps(
        {
            "intent": result.get("intent"),
            "issue_category": result.get("issue_category"),
            "last_action": suggested_action,
            "last_case_id": linked_case_id,
        },
        sort_keys=True,
    )
    conversation.updated_at = datetime.now(timezone.utc)

    add_audit_event(
        db,
        case_id=linked_case_id,
        actor=user.email,
        actor_role=user.role,
        event_type="assistant_message_processed",
        details={
            "conversation_id": conversation.conversation_id,
            "issue_category": result.get("issue_category"),
            "provider_status": result.get("provider_status", "ok"),
        },
    )
    db.commit()

    return AssistantChatResponse(
        conversation_id=conversation.conversation_id,
        customer_id=target_customer_id,
        issue_category=result.get("issue_category") or "General Inquiry",
        intent=result.get("intent"),
        suggested_action=suggested_action,
        requires_approval=bool(result.get("requires_approval", False)),
        assistant_message=assistant_text,
        suggested_actions=suggested_actions,
        policy_sources=policy_refs,
        investigation_summary=result.get("investigation_summary"),
        provider_status=result.get("provider_status", "ok"),
        linked_case_id=linked_case_id,
        simulated_mode=get_settings().simulated_execution_mode,
    )


def convert_conversation_to_case(
    db: Session,
    *,
    conversation_id: str,
    user: User,
    title: str,
    category: str,
    priority: str = "normal",
    description: str | None = None,
) -> CaseDetailResponse:
    conversation = get_conversation(db, conversation_id)
    if conversation is None:
        raise NotFoundError(f"Conversation '{conversation_id}' not found.")
    if user.role == "customer" and conversation.customer_id != user.customer_id:
        raise ForbiddenError("You do not have access to this conversation.")

    messages = list_messages_for_conversation(db, conversation.conversation_id)
    first_customer_msg = next(
        (m.content for m in messages if m.sender_role == "customer"),
        "Created from AI assistant conversation.",
    )
    case_message = (description or first_customer_msg).strip()

    case = create_support_case(
        db,
        case_id=f"CASE-{uuid4().hex[:8].upper()}",
        customer_id=conversation.customer_id,
        conversation_id=conversation.conversation_id,
        title=title.strip(),
        message=case_message,
        status="open",
        priority=priority,
        issue_category=category,
    )
    # Link unlinked messages in this conversation to the newly created case
    for msg in messages:
        if msg.case_id is None:
            msg.case_id = case.case_id

    if description and description.strip():
        add_message(
            db,
            message_id=f"MSG-{uuid4().hex[:10].upper()}",
            conversation_id=conversation.conversation_id,
            case_id=case.case_id,
            sender_role="system",
            content=f"Support case {case.case_id} created from this AI Assistant conversation.",
        )

    add_audit_event(
        db,
        case_id=case.case_id,
        actor=user.email,
        actor_role=user.role,
        event_type="case_created_from_conversation",
        details={
            "conversation_id": conversation.conversation_id,
            "category": category,
            "priority": priority,
        },
    )
    db.commit()
    return get_case_detail(db, case_id=case.case_id, user=user)


def process_complaint(
    db: Session,
    *,
    user: User,
    customer_id: str | None,
    message: str,
    conversation_id: str | None = None,
    title: str | None = None,
) -> SupportSubmitResponse:
    # Authoritative customer_id (customers can only submit for themselves)
    if user.role == "customer":
        target_customer_id = user.customer_id or customer_id or user.user_id
    else:
        target_customer_id = customer_id or user.customer_id or "UNKNOWN"

    conversation = None
    if conversation_id:
        conversation = get_conversation(db, conversation_id)
        if conversation is None:
            raise NotFoundError(f"Conversation '{conversation_id}' not found.")
        if user.role == "customer" and conversation.customer_id != target_customer_id:
            raise ForbiddenError("You do not have access to this conversation.")
        target_customer_id = conversation.customer_id
    else:
        conv_title = (title or message[:60]).strip()
        conversation = create_conversation(
            db,
            conversation_id=f"CONV-{uuid4().hex[:10].upper()}",
            customer_id=target_customer_id,
            title=conv_title,
        )

    prior_messages = list_messages_for_conversation(db, conversation.conversation_id)
    history = [{"sender_role": m.sender_role, "content": m.content} for m in prior_messages]
    prev_context = _safe_json_loads(conversation.context_json, {})

    existing_cases = list_cases_for_conversation(db, conversation.conversation_id)
    active_case = next(
        (c for c in existing_cases if c.status in {"open", "in_progress", "waiting_for_customer"}),
        None,
    )
    if active_case is None:
        case = create_support_case(
            db,
            case_id=f"CASE-{uuid4().hex[:8].upper()}",
            customer_id=target_customer_id,
            conversation_id=conversation.conversation_id,
            title=(title or message[:80]).strip(),
            message=message,
            status="in_progress",
            priority="normal",
            issue_category=prev_context.get("issue_category", "Unknown"),
        )
    else:
        case = active_case

    add_message(
        db,
        message_id=f"MSG-{uuid4().hex[:10].upper()}",
        conversation_id=conversation.conversation_id,
        case_id=case.case_id,
        sender_role="customer",
        content=message,
    )

    graph = build_support_graph(db)
    result = graph.invoke(
        {
            "customer_id": target_customer_id,
            "conversation_id": conversation.conversation_id,
            "message": message,
            "conversation_history": history,
            "previous_context": prev_context,
            "workflow_events": [],
        }
    )

    policies = result.get("policies", [])
    policy_refs = _to_policy_refs(policies)
    evidence = result.get("investigation_findings", {})
    workflow_events = result.get("workflow_events", [])
    assistant_text = result.get("final_response", "Your request has been processed.")
    suggested_actions = result.get("suggested_actions", [])

    case.intent = result.get("intent")
    case.issue_category = result.get("issue_category") or "Unknown"
    case.intent_confidence = result.get("intent_confidence")
    case.action = result.get("action")
    case.refund_amount = result.get("refund_amount")
    case.reason = result.get("reason")
    case.investigation_summary = result.get("investigation_summary")
    case.policy_sources_json = json.dumps([p.model_dump() for p in policy_refs], sort_keys=True)
    case.evidence_json = json.dumps(evidence, sort_keys=True, default=str)
    case.requires_approval = bool(result.get("requires_approval", False))
    case.status = result.get("status", "open")
    case.final_response = assistant_text
    if case.status == "resolved" and case.resolved_at is None:
        case.resolved_at = datetime.now(timezone.utc)
    if case.status == "awaiting_approval" or case.issue_category == "Billing Issue":
        case.priority = "high" if case.requires_approval else case.priority
    db.flush()

    for ev in workflow_events:
        add_workflow_event(
            db,
            case_id=case.case_id,
            stage=ev["stage"],
            status=ev["status"],
            summary=ev["summary"],
            details=ev.get("details", {}),
        )

    if result.get("execute_simulated_action") and case.action == "refund":
        execution = _execute_simulated_action(
            db,
            case=case,
            action_type=case.action,
            amount=float(case.refund_amount) if case.refund_amount is not None else None,
            details=result.get("simulated_action_details") or {},
            executed_by="ai_workflow_validated",
        )
        add_audit_event(
            db,
            case_id=case.case_id,
            actor="ai_workflow_validated",
            actor_role="system",
            event_type="simulated_action_executed",
            details={
                "action_id": execution.action_id,
                "action_type": execution.action_type,
                "amount": float(execution.amount) if execution.amount is not None else None,
                "execution_mode": "simulated",
            },
        )

    if case.requires_approval and case.status == "awaiting_approval":
        if get_pending_approval_for_case(db, case.case_id) is None:
            policy_summary = "; ".join(
                dict.fromkeys(p.title for p in policy_refs)
            ) or "No matching policy found in Knowledge Base."
            approval = create_approval(
                db,
                approval_id=f"APR-{uuid4().hex[:10].upper()}",
                case_id=case.case_id,
                action_type=case.action or "escalate",
                proposed_amount=float(case.refund_amount) if case.refund_amount is not None else None,
                evidence=evidence,
                policy_summary=policy_summary,
            )
            add_audit_event(
                db,
                case_id=case.case_id,
                actor="rules_engine",
                actor_role="system",
                event_type="approval_requested",
                details={
                    "approval_id": approval.approval_id,
                    "action_type": approval.action_type,
                    "proposed_amount": float(approval.proposed_amount) if approval.proposed_amount is not None else None,
                },
            )

    add_message(
        db,
        message_id=f"MSG-{uuid4().hex[:10].upper()}",
        conversation_id=conversation.conversation_id,
        case_id=case.case_id,
        sender_role="assistant",
        content=assistant_text,
        metadata={
            "case_id": case.case_id,
            "issue_category": case.issue_category,
            "status": case.status,
            "action": case.action,
            "refund_amount": float(case.refund_amount) if case.refund_amount is not None else None,
            "requires_approval": case.requires_approval,
            "suggested_actions": suggested_actions,
            "policy_sources": [p.model_dump() for p in policy_refs],
            "investigation_summary": case.investigation_summary,
            "simulated_mode": get_settings().simulated_execution_mode,
        },
    )

    conversation.context_json = json.dumps(
        {
            "intent": case.intent,
            "issue_category": case.issue_category,
            "last_case_id": case.case_id,
            "last_action": case.action,
            "last_status": case.status,
        },
        sort_keys=True,
    )

    add_audit_event(
        db,
        case_id=case.case_id,
        actor=user.email,
        actor_role=user.role,
        event_type="complaint_processed",
        details={
            "issue_category": case.issue_category,
            "status": case.status,
            "action": case.action,
            "requires_approval": case.requires_approval,
            "provider_status": result.get("provider_status", "ok"),
        },
    )

    db.commit()

    return SupportSubmitResponse(
        case_id=case.case_id,
        conversation_id=conversation.conversation_id,
        customer_id=target_customer_id,
        status=case.status,
        issue_category=case.issue_category,
        intent=case.intent,
        intent_confidence=case.intent_confidence,
        action=case.action,
        refund_amount=float(case.refund_amount) if case.refund_amount is not None else None,
        requires_approval=case.requires_approval,
        assistant_message=assistant_text,
        suggested_actions=suggested_actions,
        policy_sources=policy_refs,
        investigation_summary=case.investigation_summary,
        evidence=evidence,
        workflow_events=[WorkflowEventResponse(**ev) for ev in workflow_events],
        simulated_mode=get_settings().simulated_execution_mode,
        provider_status=result.get("provider_status", "ok"),
    )


def create_manual_case(
    db: Session,
    *,
    user: User,
    customer_id: str | None,
    title: str,
    category: str = "Other",
    issue_type: str | None = None,
    message: str,
    priority: str = "normal",
    transaction_id: str | None = None,
) -> CaseDetailResponse:
    target_customer_id = (
        user.customer_id or user.user_id
        if user.role == "customer"
        else (customer_id or user.customer_id or "UNKNOWN")
    )
    clean_tx_id = transaction_id.strip() if transaction_id and transaction_id.strip() else None
    if clean_tx_id:
        txs = get_transactions_by_customer_id(db, target_customer_id)
        if not any(tx.transaction_id == clean_tx_id for tx in txs):
            raise ValidationAppError(
                f"Transaction '{clean_tx_id}' does not exist for this customer."
            )
    conversation = create_conversation(
        db,
        conversation_id=f"CONV-{uuid4().hex[:10].upper()}",
        customer_id=target_customer_id,
        title=title.strip(),
    )
    case = create_support_case(
        db,
        case_id=f"CASE-{uuid4().hex[:8].upper()}",
        customer_id=target_customer_id,
        conversation_id=conversation.conversation_id,
        title=title.strip(),
        message=message.strip(),
        status="open",
        priority=priority,
        issue_category=category.strip() or "Other",
        issue_type=(issue_type.strip() if issue_type and issue_type.strip() else None),
        transaction_id=clean_tx_id,
    )
    add_message(
        db,
        message_id=f"MSG-{uuid4().hex[:10].upper()}",
        conversation_id=conversation.conversation_id,
        case_id=case.case_id,
        sender_role="customer",
        content=message.strip(),
    )
    add_audit_event(
        db,
        case_id=case.case_id,
        actor=user.email,
        actor_role=user.role,
        event_type="case_created",
        details={
            "title": title.strip(),
            "category": category,
            "issue_type": issue_type,
            "priority": priority,
            "transaction_id": clean_tx_id,
        },
    )
    # Notify administrators when a customer opens a new support case
    if user.role == "customer":
        from app.services.notification_service import create_notification
        create_notification(
            db,
            user_id=user.user_id,
            customer_id=target_customer_id,
            case_id=case.case_id,
            title=f"Case submitted: {case.case_id}",
            message=f"Your support case '{title.strip()}' has been submitted and is awaiting review.",
            notification_type="case_created",
        )
        for adm in list_admin_users(db):
            create_notification(
                db,
                user_id=adm.user_id,
                customer_id=target_customer_id,
                case_id=case.case_id,
                title=f"New case: {title.strip()[:80]}",
                message=f"{user.full_name} opened {case.case_id} ({category}, {priority} priority).",
                notification_type="case_created",
            )
    db.commit()
    return get_case_detail(db, case_id=case.case_id, user=user)


def add_case_message(
    db: Session,
    *,
    case_id: str,
    user: User,
    message: str,
    new_status: str | None = None,
) -> CaseDetailResponse:
    case = get_support_case(db, case_id)
    if case is None:
        raise NotFoundError(f"Support case '{case_id}' not found.")
    if user.role == "customer" and case.customer_id != user.customer_id:
        raise ForbiddenError("You do not have access to this support case.")
    if case.status in {"resolved", "closed"}:
        raise ConflictError(
            "This support case is resolved/closed and messages are read-only. Please open a new case for follow-up issues."
        )

    if not case.conversation_id:
        conv = create_conversation(
            db,
            conversation_id=f"CONV-{uuid4().hex[:10].upper()}",
            customer_id=case.customer_id,
            title=case.title,
        )
        case.conversation_id = conv.conversation_id
        db.flush()

    sender_role = "admin" if user.role == "admin" else "customer"
    add_message(
        db,
        message_id=f"MSG-{uuid4().hex[:10].upper()}",
        conversation_id=case.conversation_id,
        case_id=case.case_id,
        sender_role=sender_role,
        content=message.strip(),
        metadata={"sender_name": user.full_name, "sender_email": user.email},
    )

    # Update status appropriately without falsely resolving
    if user.role == "admin" and new_status:
        old_status = case.status
        case.status = new_status
        if new_status in {"resolved", "closed"} and case.resolved_at is None:
            case.resolved_at = datetime.now(timezone.utc)
        add_audit_event(
            db,
            case_id=case.case_id,
            actor=user.email,
            actor_role=user.role,
            event_type="case_status_updated",
            details={"from": old_status, "to": new_status},
        )
    elif user.role == "customer" and case.status == "waiting_for_customer":
        case.status = "open"
    elif user.role == "admin" and case.status == "open":
        case.status = "in_progress"

    case.updated_at = datetime.now(timezone.utc)
    add_audit_event(
        db,
        case_id=case.case_id,
        actor=user.email,
        actor_role=user.role,
        event_type="case_reply_added",
        details={"sender_role": sender_role},
    )
    if user.role == "admin":
        notify_customer_by_id(
            db,
            customer_id=case.customer_id,
            case_id=case.case_id,
            title=f"New reply on {case.case_id}",
            message=f"{user.full_name} replied: {message.strip()[:160]}",
            notification_type="case_update",
        )
    db.commit()
    return get_case_detail(db, case_id=case.case_id, user=user)


def suggest_case_resolution(
    db: Session, *, case_id: str, admin_user: User
) -> AiSuggestionResponse:
    """Ask the real LangGraph + RAG + Gemini workflow to suggest a resolution and persist it."""
    case = get_support_case(db, case_id)
    if case is None:
        raise NotFoundError(f"Support case '{case_id}' not found.")

    history = (
        [
            {"sender_role": m.sender_role, "content": m.content}
            for m in list_messages_for_conversation(db, case.conversation_id)
        ]
        if case.conversation_id
        else []
    )
    graph = build_support_graph(db)
    result = graph.invoke(
        {
            "customer_id": case.customer_id,
            "conversation_id": case.conversation_id,
            "message": case.message,
            "conversation_history": history,
            "previous_context": {"intent": case.intent, "issue_category": case.issue_category},
            "workflow_events": [],
        }
    )
    raw_policies = filter_relevant_policies(case, result.get("policies", []))
    policy_refs = _to_policy_refs(raw_policies)

    domain = _classify_domain(case)
    customer_obj = get_customer_by_id(db, case.customer_id)
    customer_dict = (
        {
            "customer_id": customer_obj.customer_id,
            "name": customer_obj.name,
            "status": customer_obj.status,
            "account_type": customer_obj.account_type,
            "kyc_status": customer_obj.kyc_status,
            "plan": customer_obj.plan,
        }
        if customer_obj
        else None
    )
    tx_rows = get_transactions_by_customer_id(db, case.customer_id)
    all_tx_dicts = [
        {
            "transaction_id": tx.transaction_id,
            "account_id": tx.account_id,
            "reference_id": tx.reference_id,
            "related_reference": tx.related_reference,
            "amount": float(tx.amount),
            "currency": tx.currency,
            "transaction_type": tx.transaction_type,
            "direction": tx.direction,
            "merchant_or_beneficiary": tx.merchant_or_beneficiary,
            "description": tx.description,
            "payment_method": tx.payment_method,
            "status": tx.status,
            "created_at": tx.created_at.isoformat() if tx.created_at else None,
        }
        for tx in tx_rows
    ]
    tx_dicts = filter_relevant_transactions(case, all_tx_dicts)

    loan_dicts: list[dict] = []
    repayment_dicts: list[dict] = []
    if domain == "loan_emi":
        loans_q = list(
            db.scalars(select(Loan).where(Loan.customer_id == case.customer_id).order_by(Loan.loan_id.asc())).all()
        )
        loan_dicts = [
            {
                "loan_id": l.loan_id,
                "loan_type": l.loan_type,
                "principal_amount": float(l.principal_amount),
                "interest_rate": l.interest_rate,
                "outstanding_amount": float(l.outstanding_amount),
                "emi_amount": float(l.emi_amount),
                "tenure_months": l.tenure_months,
                "next_due_date": l.next_due_date,
                "status": l.status,
            }
            for l in loans_q
        ]
        reps_q = list(
            db.scalars(
                select(LoanRepayment)
                .where(LoanRepayment.customer_id == case.customer_id)
                .order_by(LoanRepayment.installment_number.asc())
            ).all()
        )
        repayment_dicts = [
            {
                "repayment_id": r.repayment_id,
                "loan_id": r.loan_id,
                "installment_number": r.installment_number,
                "due_date": r.due_date,
                "paid_date": r.paid_date,
                "amount": float(r.amount),
                "status": r.status,
                "transaction_id": r.transaction_id,
            }
            for r in reps_q
        ]

    analysis = (result.get("investigation_findings") or {}).get("analysis") or {
        "completed_count": sum(1 for t in tx_dicts if t["status"] in {"successful", "completed"}),
        "pending_count": sum(1 for t in tx_dicts if t["status"] == "pending"),
        "failed_count": sum(1 for t in tx_dicts if t["status"] == "failed"),
        "has_duplicate_charges": bool(
            (result.get("investigation_findings") or {}).get("duplicate_detected")
        ),
        "recommended_duplicate_refund_amount": float(result.get("refund_amount") or 0.0),
    }

    verified_facts, customer_claims, missing_info = build_facts_and_claims(
        case=case,
        customer=customer_dict,
        transactions=tx_dicts,
        analysis=analysis,
        policies=raw_policies,
        loans=loan_dicts,
        repayments=repayment_dicts,
    )

    rec_action = result.get("action") or "request_more_information"
    requires_approval = bool(result.get("requires_approval", False))
    reasoning = result.get("reason") or "Review policy guidance and respond to the customer."
    suggested_reply = result.get("final_response") or ""

    # Evidence-driven contextual override so recommendations strictly match verified records
    conv_customer_replies = " ".join(
        m["content"].lower() for m in history if m.get("sender_role") == "customer"
    )
    if domain == "security_fraud":
        rec_action = "escalate"
        requires_approval = True
        reasoning = (
            "Suspicious or unauthorized transaction reports require mandatory escalation for specialist human review. "
            "Do not confirm fraud or close the case before investigation completes."
        )
    elif domain == "duplicate":
        succ_dups = [t for t in tx_dicts if str(t.get("status") or "").lower() in {"successful", "completed"}]
        if len(succ_dups) >= 2:
            rec_action = "refund"
            requires_approval = True
            pair_ids = ", ".join(t["transaction_id"] for t in succ_dups[:2])
            reasoning = (
                f"Two matching successful debit records ({pair_ids}) are verified in the ledger. "
                "Recommend reviewing the refund request for explicit human approval under Refund Policy (Demo)."
            )
        else:
            rec_action = "request_more_information"
            requires_approval = False
            reasoning = (
                "Insufficient evidence to confirm a duplicate payment — two successful matching debits were not found. "
                "Request the second transaction ID or bank statement reference before deciding."
            )
    elif domain == "refund":
        ref_rows = [t for t in tx_dicts if "refund" in str(t.get("transaction_type") or "").lower()]
        done_ref = next((r for r in ref_rows if str(r.get("status") or "").lower() in {"successful", "completed"}), None)
        pend_ref = next((r for r in ref_rows if str(r.get("status") or "").lower() == "pending"), None)
        if done_ref:
            rec_action = "explain_billing"
            requires_approval = False
            reasoning = (
                f"Verified refund {done_ref['transaction_id']} ({done_ref.get('currency', 'INR')} {done_ref['amount']:,.2f}) "
                "is already completed/credited in the ledger. Explain the verified refund status instead of issuing another refund."
            )
        elif pend_ref:
            rec_action = "explain_billing"
            requires_approval = False
            reasoning = (
                f"Refund {pend_ref['transaction_id']} ({pend_ref.get('currency', 'INR')} {pend_ref['amount']:,.2f}) "
                "is currently pending settlement (5–7 business days). Do not issue a duplicate refund; resolve with settlement guidance."
            )
        else:
            rec_action = "request_more_information"
            requires_approval = False
            reasoning = (
                "No linked refund entry is recorded yet for this purchase. "
                "Request the merchant refund confirmation reference before approving or rejecting."
            )
    elif domain in {"upi", "transaction"}:
        failed_tx = next((t for t in tx_dicts if str(t.get("status") or "").lower() == "failed"), None)
        if failed_tx:
            customer_confirmed_no_debit = any(
                p in conv_customer_replies
                for p in ("no completed debit", "not debited", "no debit", "wasn't debited", "not deducted", "only the failed attempt")
            )
            if customer_confirmed_no_debit:
                rec_action = "no_action"
                requires_approval = False
                reasoning = (
                    f"Transaction {failed_tx['transaction_id']} is recorded as FAILED and the customer confirmed no debit cleared on their statement. "
                    "Recommend Reject & Resolve (no manual refund required)."
                )
            else:
                rec_action = "request_more_information"
                requires_approval = False
                reasoning = (
                    f"Transaction {failed_tx['transaction_id']} is recorded as FAILED with no reversal entry linked. "
                    "Request confirmation from the customer's bank statement/UPI app on whether funds actually left the account before resolving."
                )
        elif not tx_dicts:
            rec_action = "request_more_information"
            requires_approval = False
            reasoning = (
                "No matching transaction evidence was found for this complaint. "
                "Request the transaction ID, date, amount, or UTR before making a decision."
            )
    elif domain == "loan_emi":
        if loan_dicts and repayment_dicts:
            paid_cnt = sum(1 for r in repayment_dicts if str(r.get("status") or "").lower() == "paid")
            reasoning = (
                f"Loan {loan_dicts[0]['loan_id']} schedule shows {paid_cnt}/{len(repayment_dicts)} installment(s) paid with matching EMI transactions. "
                "No duplicate EMI debit is recorded — confirm status and resolve, or escalate only if external mismatch proof is provided."
            )
            rec_action = "explain_billing"
            requires_approval = False
        else:
            rec_action = "request_more_information"
            requires_approval = False
            reasoning = "Loan or repayment records were insufficient to verify this EMI claim. Request the loan ID and debit reference."
    settings = get_settings()
    model_used = (
        settings.gemini_model
        if settings.llm_provider == "gemini"
        else settings.groq_model
    )

    risks: list[str] = []
    if requires_approval:
        risks.append("Decision requires explicit human admin approval under company rules.")
    if not raw_policies:
        risks.append("No matching knowledge-base policy retrieved — avoid inventing rules.")
    if missing_info:
        risks.append("Incomplete evidence available in database.")
    uncertainty_note = (
        "Evidence is incomplete; confirm missing details with the customer before finalizing."
        if missing_info
        else "Grounded in retrieved company policy and verified PostgreSQL records."
    )

    rec = create_ai_recommendation(
        db,
        case=case,
        recommended_action=rec_action,
        requires_approval=requires_approval,
        confidence=result.get("intent_confidence"),
        reasoning=reasoning,
        verified_facts=verified_facts,
        customer_claims=customer_claims,
        missing_information=missing_info,
        policy_sources=[p.model_dump() for p in policy_refs],
        suggested_reply=suggested_reply,
        model_used=f"{settings.llm_provider}:{model_used}",
        complaint_summary=case.title,
        predicted_category=result.get("issue_category") or case.issue_category,
        priority_classification=case.priority,
        root_cause_analysis=result.get("investigation_summary") or reasoning,
        risk_indicators=risks,
        uncertainty_note=uncertainty_note,
        data_source=case.data_source or "real",
    )

    case.investigation_summary = result.get("investigation_summary")
    case.policy_sources_json = json.dumps([p.model_dump() for p in policy_refs], sort_keys=True)
    case.intent = result.get("intent") or case.intent
    case.intent_confidence = result.get("intent_confidence") or case.intent_confidence
    add_audit_event(
        db,
        case_id=case.case_id,
        actor=admin_user.email,
        actor_role=admin_user.role,
        event_type="ai_suggestion_generated",
        details={
            "recommendation_id": rec.recommendation_id,
            "recommended_action": rec_action,
            "requires_approval": requires_approval,
            "provider_status": result.get("provider_status", "ok"),
        },
    )
    db.commit()

    return AiSuggestionResponse(
        recommendation_id=rec.recommendation_id,
        case_id=case.case_id,
        issue_category=result.get("issue_category") or case.issue_category,
        recommendation_type=rec.recommendation_type,
        recommended_action=rec_action,
        reasoning=reasoning,
        verified_facts=verified_facts,
        customer_claims=customer_claims,
        missing_information=missing_info,
        requires_approval=requires_approval,
        suggested_reply=suggested_reply,
        policy_sources=policy_refs,
        investigation_summary=result.get("investigation_summary"),
        provider_status=result.get("provider_status", "ok"),
    )


def list_cases_for_user(
    db: Session,
    *,
    user: User,
    status_filter: str | None = None,
    category_filter: str | None = None,
    priority_filter: str | None = None,
    search: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[CaseListItemResponse]:
    customer_scope = user.customer_id if user.role == "customer" else None
    if user.role == "customer" and not customer_scope:
        return []

    cases = list_support_cases(
        db,
        customer_id=customer_scope,
        status_filter=status_filter,
        category_filter=category_filter,
        priority_filter=priority_filter,
        search=search,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
    customer_cache: dict[str, str] = {}
    agent_cache: dict[str, str] = {}
    items: list[CaseListItemResponse] = []
    for c in cases:
        if c.customer_id not in customer_cache:
            cust = get_customer_by_id(db, c.customer_id)
            customer_cache[c.customer_id] = cust.name if cust else c.customer_id
        latest_update = c.resolution_note or c.final_response or c.investigation_summary or c.reason
        if latest_update and len(latest_update) > 140:
            latest_update = latest_update[:140].strip() + "..."
        items.append(
            CaseListItemResponse(
                case_id=c.case_id,
                customer_id=c.customer_id,
                customer_name=customer_cache[c.customer_id],
                conversation_id=c.conversation_id,
                title=c.title,
                message=c.message,
                status=c.status,
                priority=c.priority,
                issue_category=c.issue_category,
                issue_type=c.issue_type,
                data_source=c.data_source or "real",
                intent=c.intent,
                action=c.action,
                refund_amount=float(c.refund_amount) if c.refund_amount is not None else None,
                requires_approval=c.requires_approval,
                assigned_to_user_id=c.assigned_to_user_id,
                assigned_agent_name=_resolve_agent_name(db, agent_cache, c.assigned_to_user_id),
                transaction_id=c.transaction_id,
                admin_decision=c.admin_decision,
                resolution_note=c.resolution_note,
                resolved_at=c.resolved_at.isoformat() if c.resolved_at else None,
                latest_update=latest_update,
                created_at=c.created_at.isoformat() if c.created_at else None,
                updated_at=c.updated_at.isoformat() if c.updated_at else None,
            )
        )
    return items


def get_case_detail(
    db: Session, *, case_id: str, user: User
) -> CaseDetailResponse:
    case = get_support_case(db, case_id)
    if case is None:
        raise NotFoundError(f"Support case '{case_id}' not found.")
    if user.role == "customer" and case.customer_id != user.customer_id:
        raise ForbiddenError("You do not have access to this support case.")

    customer = get_customer_by_id(db, case.customer_id)
    customer_dict = (
        {
            "customer_id": customer.customer_id,
            "name": customer.name,
            "email": customer.email,
            "phone": customer.phone,
            "account_type": customer.account_type,
            "customer_segment": customer.customer_segment,
            "kyc_status": customer.kyc_status,
            "plan": customer.plan,
            "status": customer.status,
        }
        if customer
        else None
    )
    # Attach ONLY domain-relevant financial records (never dump unrelated transactions or loans)
    domain = _classify_domain(case)
    all_raw_txs = [
        {
            "transaction_id": tx.transaction_id,
            "account_id": tx.account_id,
            "reference_id": tx.reference_id,
            "related_reference": tx.related_reference,
            "amount": float(tx.amount),
            "currency": tx.currency,
            "transaction_type": tx.transaction_type,
            "direction": tx.direction,
            "merchant_or_beneficiary": tx.merchant_or_beneficiary,
            "description": tx.description,
            "payment_method": tx.payment_method,
            "status": tx.status,
            "created_at": tx.created_at.isoformat() if tx.created_at else None,
        }
        for tx in get_transactions_by_customer_id(db, case.customer_id)
    ]
    txs = filter_relevant_transactions(case, all_raw_txs)

    case_loans: list[dict] = []
    case_repayments: list[dict] = []
    if domain == "loan_emi":
        case_loans = [
            {
                "loan_id": l.loan_id,
                "loan_type": l.loan_type,
                "principal_amount": float(l.principal_amount),
                "interest_rate": l.interest_rate,
                "outstanding_amount": float(l.outstanding_amount),
                "emi_amount": float(l.emi_amount),
                "tenure_months": l.tenure_months,
                "next_due_date": l.next_due_date,
                "status": l.status,
            }
            for l in db.scalars(select(Loan).where(Loan.customer_id == case.customer_id).order_by(Loan.loan_id.asc())).all()
        ]
        case_repayments = [
            {
                "repayment_id": r.repayment_id,
                "loan_id": r.loan_id,
                "installment_number": r.installment_number,
                "due_date": r.due_date,
                "paid_date": r.paid_date,
                "amount": float(r.amount),
                "status": r.status,
                "transaction_id": r.transaction_id,
            }
            for r in db.scalars(
                select(LoanRepayment)
                .where(LoanRepayment.customer_id == case.customer_id)
                .order_by(LoanRepayment.installment_number.asc())
            ).all()
        ]
    messages = (
        [
            MessageResponse(
                message_id=m.message_id,
                conversation_id=m.conversation_id,
                case_id=m.case_id,
                sender_role=m.sender_role,
                content=m.content,
                metadata=_safe_json_loads(m.metadata_json, {}),
                created_at=m.created_at.isoformat() if m.created_at else None,
            )
            for m in list_messages_for_conversation(db, case.conversation_id)
        ]
        if case.conversation_id
        else []
    )
    approvals = [
        ApprovalSummaryInCase(
            approval_id=a.approval_id,
            status=a.status,
            action_type=a.action_type,
            proposed_amount=float(a.proposed_amount) if a.proposed_amount is not None else None,
            reviewer=a.reviewer,
            reviewer_comments=a.reviewer_comments,
            created_at=a.created_at.isoformat() if a.created_at else None,
            decided_at=a.decided_at.isoformat() if a.decided_at else None,
        )
        for a in list_approvals_for_case(db, case.case_id)
    ]
    executions = [
        ActionExecutionSummary(
            action_id=e.action_id,
            action_type=e.action_type,
            amount=float(e.amount) if e.amount is not None else None,
            execution_mode=e.execution_mode,
            status=e.status,
            verified=e.verified,
            executed_by=e.executed_by,
            result=_safe_json_loads(e.result_json, {}),
            created_at=e.created_at.isoformat() if e.created_at else None,
        )
        for e in list_action_executions_for_case(db, case.case_id)
    ]
    wf_events = [
        WorkflowEventResponse(
            stage=w.stage,
            status=w.status,
            summary=w.summary,
            details=_safe_json_loads(w.details_json, {}),
            created_at=w.created_at.isoformat() if w.created_at else None,
        )
        for w in list_workflow_events(db, case.case_id)
    ]
    audit_events = [
        AuditEventResponse(
            actor=a.actor,
            actor_role=a.actor_role,
            event_type=a.event_type,
            details=_safe_json_loads(a.details_json, {}),
            created_at=a.created_at.isoformat() if a.created_at else None,
        )
        for a in list_audit_events_for_case(db, case.case_id)
    ]
    policy_raw = _safe_json_loads(case.policy_sources_json, [])
    policy_refs: list[PolicySourceRef] = []
    if isinstance(policy_raw, list):
        for p in policy_raw:
            if not isinstance(p, dict):
                continue
            try:
                policy_refs.append(
                    PolicySourceRef(
                        document_id=str(p.get("document_id") or ""),
                        chunk_id=p.get("chunk_id"),
                        title=str(p.get("title") or "Company Policy"),
                        category=p.get("category"),
                        section=p.get("section"),
                        snippet=str(p.get("snippet") or p.get("content") or ""),
                        score=float(p.get("score") or 0.0),
                    )
                )
            except (TypeError, ValueError):
                continue
    agent_cache: dict[str, str] = {}

    return CaseDetailResponse(
        case_id=case.case_id,
        customer_id=case.customer_id,
        customer=customer_dict,
        conversation_id=case.conversation_id,
        title=case.title,
        message=case.message,
        status=case.status,
        priority=case.priority,
        issue_category=case.issue_category,
        issue_type=case.issue_type,
        data_source=case.data_source or "real",
        intent=case.intent,
        intent_confidence=case.intent_confidence,
        action=case.action,
        refund_amount=float(case.refund_amount) if case.refund_amount is not None else None,
        reason=case.reason,
        investigation_summary=case.investigation_summary,
        requires_approval=case.requires_approval,
        assigned_to_user_id=case.assigned_to_user_id,
        assigned_agent_name=_resolve_agent_name(db, agent_cache, case.assigned_to_user_id),
        transaction_id=case.transaction_id,
        admin_decision=case.admin_decision,
        resolution_note=case.resolution_note,
        resolved_at=case.resolved_at.isoformat() if case.resolved_at else None,
        final_response=case.final_response,
        policy_sources=policy_refs,
        evidence=_safe_json_loads(case.evidence_json, {}),
        domain=domain,
        transactions=txs,
        loans=case_loans,
        repayments=case_repayments,
        messages=messages,
        approvals=approvals,
        executions=executions,
        workflow_events=wf_events,
        audit_events=audit_events,
        simulated_mode=get_settings().simulated_execution_mode,
        created_at=case.created_at.isoformat() if case.created_at else None,
        updated_at=case.updated_at.isoformat() if case.updated_at else None,
    )


def update_case_status(
    db: Session,
    *,
    case_id: str,
    new_status: str | None,
    priority: str | None = None,
    note: str | None = None,
    resolution_note: str | None = None,
    assigned_to_user_id: str | None = None,
    update_assignment: bool = False,
    actor: User,
) -> CaseDetailResponse:
    case = get_support_case(db, case_id)
    if case is None:
        raise NotFoundError(f"Support case '{case_id}' not found.")

    changes: dict = {}
    if new_status and new_status != case.status:
        changes["status"] = {"from": case.status, "to": new_status}
        case.status = new_status
        if new_status in {"resolved", "closed"} and case.resolved_at is None:
            case.resolved_at = datetime.now(timezone.utc)
        elif new_status in {"open", "in_progress", "waiting_for_customer"}:
            case.resolved_at = None

    if priority and priority != case.priority:
        changes["priority"] = {"from": case.priority, "to": priority}
        case.priority = priority

    if resolution_note is not None:
        case.resolution_note = resolution_note.strip() or None
        changes["resolution_note"] = case.resolution_note or ""

    if update_assignment:
        if assigned_to_user_id:
            agent = get_user_by_id(db, assigned_to_user_id)
            if agent is None or agent.role != "admin":
                raise ValidationAppError("Assigned agent must be an active administrator account.")
            case.assigned_to_user_id = agent.user_id
            changes["assigned_to"] = agent.email
        else:
            case.assigned_to_user_id = None
            changes["assigned_to"] = None

    if note:
        changes["note"] = note.strip()

    case.updated_at = datetime.now(timezone.utc)
    add_audit_event(
        db,
        case_id=case.case_id,
        actor=actor.email,
        actor_role=actor.role,
        event_type="case_updated",
        details=changes,
    )
    if case.conversation_id and (note or (new_status in {"resolved", "closed"} and resolution_note)):
        text_note = resolution_note.strip() if (new_status in {"resolved", "closed"} and resolution_note) else (note or "").strip()
        if text_note:
            add_message(
                db,
                message_id=f"MSG-{uuid4().hex[:10].upper()}",
                conversation_id=case.conversation_id,
                case_id=case.case_id,
                sender_role="system",
                content=(
                    f"Case status updated to '{case.status}': {text_note}"
                    if new_status
                    else text_note
                ),
            )
    if "status" in changes:
        notify_customer_by_id(
            db,
            customer_id=case.customer_id,
            case_id=case.case_id,
            title=f"Case {case.case_id} updated",
            message=(
                f"Status changed from '{changes['status']['from']}' to '{changes['status']['to']}'."
                + (f" Note: {resolution_note.strip()[:140]}" if resolution_note else "")
            ),
            notification_type="case_update",
        )
    db.commit()
    return get_case_detail(db, case_id=case.case_id, user=actor)


def apply_admin_case_decision(
    db: Session,
    *,
    case_id: str,
    decision: str,
    reason: str,
    admin_user: User,
) -> CaseDetailResponse:
    """Single-place admin decision workflow directly inside Support Case Detail."""
    from sqlalchemy import select as sa_select

    case = get_support_case(db, case_id)
    if case is None:
        raise NotFoundError(f"Support case '{case_id}' not found.")

    clean_reason = reason.strip()
    if decision in {"reject_resolve", "request_info", "escalate"} and not clean_reason:
        raise ValidationAppError("A clear reason or message is required for this decision.")
    if case.status in {"resolved", "closed"} and decision in {"approve_resolve", "reject_resolve"}:
        raise ConflictError(f"Case '{case_id}' is already {case.status}. Duplicate final decisions are not permitted.")

    now = datetime.now(timezone.utc)
    latest_rec = db.scalar(
        sa_select(AiRecommendation)
        .where(AiRecommendation.case_id == case.case_id)
        .order_by(AiRecommendation.created_at.desc(), AiRecommendation.id.desc())
    )

    if decision == "approve_resolve":
        if latest_rec is not None:
            latest_rec.status = "accepted"
            latest_rec.reviewed_by = admin_user.email
            latest_rec.review_notes = clean_reason or "Approved and resolved by administrator."
            latest_rec.reviewed_at = now
        case.admin_decision = "approved"
        case.status = "resolved"
        case.resolved_at = now
        case.resolution_note = clean_reason or "AI recommendation approved and case resolved by administrator."
        ntf_title = f"Case {case.case_id} resolved"
        ntf_msg = f"Your case '{case.title}' has been reviewed and resolved. {case.resolution_note[:160]}"
        event_type = "admin_approved_and_resolved"
    elif decision == "reject_resolve":
        if latest_rec is not None:
            latest_rec.status = "rejected"
            latest_rec.reviewed_by = admin_user.email
            latest_rec.review_notes = clean_reason
            latest_rec.reviewed_at = now
        case.admin_decision = "rejected"
        case.status = "resolved"
        case.resolved_at = now
        case.resolution_note = clean_reason
        ntf_title = f"Case {case.case_id} resolved"
        ntf_msg = f"Final decision recorded for '{case.title}': {clean_reason[:180]}"
        event_type = "admin_rejected_and_resolved"
    elif decision == "request_info":
        case.status = "waiting_for_customer"
        if case.conversation_id:
            add_message(
                db,
                message_id=f"MSG-{uuid4().hex[:10].upper()}",
                conversation_id=case.conversation_id,
                case_id=case.case_id,
                sender_role="admin",
                content=clean_reason,
                metadata={"sender_name": admin_user.full_name, "type": "info_request"},
            )
        ntf_title = f"Action needed on {case.case_id}"
        ntf_msg = f"Support requested more information: {clean_reason[:180]}"
        event_type = "admin_requested_info"
    else:  # escalate
        case.status = "escalated"
        case.admin_decision = "escalated"
        case.reason = clean_reason
        ntf_title = f"Case {case.case_id} escalated"
        ntf_msg = f"Your case '{case.title}' has been escalated for specialist review."
        event_type = "admin_escalated_case"

    case.updated_at = now
    add_audit_event(
        db,
        case_id=case.case_id,
        actor=admin_user.email,
        actor_role=admin_user.role,
        event_type=event_type,
        details={"decision": decision, "reason": clean_reason, "new_status": case.status},
    )
    notify_customer_by_id(
        db,
        customer_id=case.customer_id,
        case_id=case.case_id,
        title=ntf_title,
        message=ntf_msg,
        notification_type="case_update",
    )
    db.commit()
    return get_case_detail(db, case_id=case.case_id, user=admin_user)


def list_conversations_for_user(
    db: Session, *, user: User, limit: int = 50
) -> list[ConversationSummaryResponse]:
    customer_scope = user.customer_id if user.role == "customer" else None
    if user.role == "customer" and not customer_scope:
        return []
    convs = list_conversations(db, customer_id=customer_scope, limit=limit)
    results: list[ConversationSummaryResponse] = []
    for conv in convs:
        msgs = list_messages_for_conversation(db, conv.conversation_id)
        linked = list_cases_for_conversation(db, conv.conversation_id)
        latest = msgs[-1].content[:120] if msgs else None
        results.append(
            ConversationSummaryResponse(
                conversation_id=conv.conversation_id,
                customer_id=conv.customer_id,
                title=conv.title,
                status=conv.status,
                message_count=len(msgs),
                latest_message=latest,
                linked_case_id=linked[0].case_id if linked else None,
                created_at=conv.created_at.isoformat() if conv.created_at else None,
                updated_at=conv.updated_at.isoformat() if conv.updated_at else None,
            )
        )
    return results


def get_conversation_detail(
    db: Session, *, conversation_id: str, user: User
) -> ConversationDetailResponse:
    conv = get_conversation(db, conversation_id)
    if conv is None:
        raise NotFoundError(f"Conversation '{conversation_id}' not found.")
    if user.role == "customer" and conv.customer_id != user.customer_id:
        raise ForbiddenError("You do not have access to this conversation.")
    msgs = list_messages_for_conversation(db, conv.conversation_id)
    linked = list_cases_for_conversation(db, conv.conversation_id)
    return ConversationDetailResponse(
        conversation_id=conv.conversation_id,
        customer_id=conv.customer_id,
        title=conv.title,
        status=conv.status,
        context=_safe_json_loads(conv.context_json, {}),
        messages=[
            MessageResponse(
                message_id=m.message_id,
                conversation_id=m.conversation_id,
                case_id=m.case_id,
                sender_role=m.sender_role,
                content=m.content,
                metadata=_safe_json_loads(m.metadata_json, {}),
                created_at=m.created_at.isoformat() if m.created_at else None,
            )
            for m in msgs
        ],
        linked_case_ids=[c.case_id for c in linked],
        created_at=conv.created_at.isoformat() if conv.created_at else None,
        updated_at=conv.updated_at.isoformat() if conv.updated_at else None,
    )
