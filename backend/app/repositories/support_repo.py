from datetime import datetime
import json

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    ActionExecution,
    AuditEvent,
    Conversation,
    Message,
    SupportCase,
    WorkflowEvent,
)


def create_conversation(
    db: Session,
    *,
    conversation_id: str,
    customer_id: str,
    title: str = "Support Conversation",
) -> Conversation:
    conv = Conversation(
        conversation_id=conversation_id,
        customer_id=customer_id,
        title=title[:255],
        status="active",
        context_json="{}",
    )
    db.add(conv)
    db.flush()
    return conv


def get_conversation(db: Session, conversation_id: str) -> Conversation | None:
    return db.scalar(
        select(Conversation).where(Conversation.conversation_id == conversation_id)
    )


def list_conversations(
    db: Session,
    *,
    customer_id: str | None = None,
    limit: int = 50,
) -> list[Conversation]:
    stmt = select(Conversation)
    if customer_id:
        stmt = stmt.where(Conversation.customer_id == customer_id)
    stmt = stmt.order_by(Conversation.updated_at.desc(), Conversation.id.desc()).limit(limit)
    return list(db.scalars(stmt).all())


def add_message(
    db: Session,
    *,
    message_id: str,
    conversation_id: str,
    sender_role: str,
    content: str,
    case_id: str | None = None,
    metadata: dict | None = None,
) -> Message:
    msg = Message(
        message_id=message_id,
        conversation_id=conversation_id,
        case_id=case_id,
        sender_role=sender_role,
        content=content,
        metadata_json=json.dumps(metadata or {}, sort_keys=True),
    )
    db.add(msg)
    db.flush()
    return msg


def list_messages_for_conversation(
    db: Session, conversation_id: str
) -> list[Message]:
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
    )
    return list(db.scalars(stmt).all())


def create_support_case(
    db: Session,
    *,
    case_id: str,
    customer_id: str,
    conversation_id: str | None,
    title: str,
    message: str,
    status: str = "open",
    priority: str = "normal",
    issue_category: str = "Unknown",
    issue_type: str | None = None,
    transaction_id: str | None = None,
) -> SupportCase:
    case = SupportCase(
        case_id=case_id,
        customer_id=customer_id,
        conversation_id=conversation_id,
        title=title[:255],
        message=message,
        status=status,
        priority=priority,
        issue_category=issue_category,
        issue_type=issue_type,
        transaction_id=transaction_id,
    )
    db.add(case)
    db.flush()
    return case


def get_support_case(db: Session, case_id: str) -> SupportCase | None:
    return db.scalar(select(SupportCase).where(SupportCase.case_id == case_id))


def list_support_cases(
    db: Session,
    *,
    customer_id: str | None = None,
    status_filter: str | None = None,
    category_filter: str | None = None,
    priority_filter: str | None = None,
    search: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[SupportCase]:
    stmt = select(SupportCase)
    if customer_id:
        stmt = stmt.where(SupportCase.customer_id == customer_id)
    if status_filter:
        stmt = stmt.where(SupportCase.status == status_filter)
    if category_filter:
        stmt = stmt.where(SupportCase.issue_category == category_filter)
    if priority_filter:
        stmt = stmt.where(SupportCase.priority == priority_filter)
    if date_from:
        stmt = stmt.where(SupportCase.created_at >= date_from)
    if date_to:
        stmt = stmt.where(SupportCase.created_at <= date_to)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                SupportCase.case_id.ilike(pattern),
                SupportCase.customer_id.ilike(pattern),
                SupportCase.title.ilike(pattern),
                SupportCase.message.ilike(pattern),
                SupportCase.issue_category.ilike(pattern),
            )
        )
    stmt = (
        stmt.order_by(SupportCase.created_at.desc(), SupportCase.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def list_cases_for_conversation(db: Session, conversation_id: str) -> list[SupportCase]:
    stmt = (
        select(SupportCase)
        .where(SupportCase.conversation_id == conversation_id)
        .order_by(SupportCase.created_at.desc(), SupportCase.id.desc())
    )
    return list(db.scalars(stmt).all())


def count_cases_for_customer(db: Session, customer_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(SupportCase.id)).where(
                SupportCase.customer_id == customer_id
            )
        )
        or 0
    )


def add_workflow_event(
    db: Session,
    *,
    case_id: str,
    stage: str,
    status: str,
    summary: str,
    details: dict | None = None,
) -> WorkflowEvent:
    event = WorkflowEvent(
        case_id=case_id,
        stage=stage,
        status=status,
        summary=summary,
        details_json=json.dumps(details or {}, sort_keys=True),
    )
    db.add(event)
    db.flush()
    return event


def list_workflow_events(db: Session, case_id: str) -> list[WorkflowEvent]:
    stmt = (
        select(WorkflowEvent)
        .where(WorkflowEvent.case_id == case_id)
        .order_by(WorkflowEvent.created_at.asc(), WorkflowEvent.id.asc())
    )
    return list(db.scalars(stmt).all())


def add_audit_event(
    db: Session,
    *,
    case_id: str | None,
    event_type: str,
    actor: str = "system",
    actor_role: str = "system",
    details: dict | None = None,
) -> AuditEvent:
    event = AuditEvent(
        case_id=case_id,
        actor=actor,
        actor_role=actor_role,
        event_type=event_type,
        details_json=json.dumps(details or {}, sort_keys=True),
    )
    db.add(event)
    db.flush()
    return event


def list_audit_events_for_case(db: Session, case_id: str) -> list[AuditEvent]:
    stmt = (
        select(AuditEvent)
        .where(AuditEvent.case_id == case_id)
        .order_by(AuditEvent.created_at.asc(), AuditEvent.id.asc())
    )
    return list(db.scalars(stmt).all())


def list_recent_audit_events(db: Session, limit: int = 15) -> list[AuditEvent]:
    stmt = (
        select(AuditEvent)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def get_action_by_idempotency_key(
    db: Session, idempotency_key: str
) -> ActionExecution | None:
    return db.scalar(
        select(ActionExecution).where(
            ActionExecution.idempotency_key == idempotency_key
        )
    )


def list_action_executions_for_case(
    db: Session, case_id: str
) -> list[ActionExecution]:
    stmt = (
        select(ActionExecution)
        .where(ActionExecution.case_id == case_id)
        .order_by(ActionExecution.created_at.asc(), ActionExecution.id.asc())
    )
    return list(db.scalars(stmt).all())
