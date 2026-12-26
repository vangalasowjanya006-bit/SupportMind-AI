"""Read-only, secret-safe Database Explorer service (admin-only)."""

from decimal import Decimal
import json
import math
from typing import Any

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import (
    ActionExecution,
    AiRecommendation,
    Approval,
    AuditEvent,
    Conversation,
    Customer,
    DocumentChunk,
    KnowledgeDocument,
    Message,
    Notification,
    PaymentWebhookEvent,
    PublicComplaint,
    RefundRequest,
    SupportCase,
    Transaction,
    User,
    WorkflowEvent,
)
from app.schemas.explorer import (
    ExplorerRecordDetail,
    ExplorerTablePage,
    ExplorerTableSummary,
)

# Strictly allowlisted safe columns — password_hash, raw vector blobs, tokens & secrets are NEVER exposed.
TABLE_REGISTRY: dict[str, dict[str, Any]] = {
    "customers": {
        "model": Customer,
        "label": "Customers",
        "description": "Registered and synthetic customer profiles.",
        "id_col": "customer_id",
        "columns": ["customer_id", "name", "email", "plan", "status", "data_source", "created_at"],
        "search_cols": ["customer_id", "name", "email", "plan", "data_source"],
        "status_col": "status",
    },
    "users": {
        "model": User,
        "label": "User Accounts",
        "description": "Authenticated platform users (password hashes excluded).",
        "id_col": "user_id",
        "columns": ["user_id", "email", "full_name", "role", "customer_id", "is_active", "created_at"],
        "search_cols": ["user_id", "email", "full_name", "customer_id"],
        "status_col": "role",
    },
    "support_cases": {
        "model": SupportCase,
        "label": "Support Cases",
        "description": "Customer-submitted support tickets and workflow outcomes.",
        "id_col": "case_id",
        "columns": [
            "case_id",
            "customer_id",
            "conversation_id",
            "title",
            "issue_category",
            "priority",
            "status",
            "assigned_to_user_id",
            "refund_amount",
            "created_at",
            "updated_at",
            "resolved_at",
        ],
        "search_cols": ["case_id", "customer_id", "title", "issue_category", "message"],
        "status_col": "status",
    },
    "conversations": {
        "model": Conversation,
        "label": "Conversations",
        "description": "Persistent AI assistant and case message threads.",
        "id_col": "conversation_id",
        "columns": ["conversation_id", "customer_id", "title", "status", "created_at", "updated_at"],
        "search_cols": ["conversation_id", "customer_id", "title"],
        "status_col": "status",
    },
    "messages": {
        "model": Message,
        "label": "Messages",
        "description": "Individual messages across customer, AI assistant, and admin roles.",
        "id_col": "message_id",
        "columns": ["message_id", "conversation_id", "case_id", "sender_role", "content", "created_at"],
        "search_cols": ["message_id", "conversation_id", "case_id", "content"],
        "status_col": "sender_role",
    },
    "public_complaints": {
        "model": PublicComplaint,
        "label": "Public Dataset (Bitext)",
        "description": "Cleaned support records imported from verified Bitext Customer Support Dataset (CDLA-Sharing-1.0).",
        "id_col": "source_record_id",
        "columns": [
            "source_record_id",
            "dataset_name",
            "product_category",
            "sub_issue",
            "company_response",
            "submitted_date",
            "data_source",
        ],
        "search_cols": ["source_record_id", "product_category", "sub_issue", "complaint_text"],
        "status_col": "product_category",
    },
    "transactions": {
        "model": Transaction,
        "label": "Transactions",
        "description": "Payment and billing records linked to customers.",
        "id_col": "transaction_id",
        "columns": [
            "transaction_id",
            "customer_db_id",
            "amount",
            "currency",
            "transaction_type",
            "description",
            "payment_method",
            "status",
            "reference_id",
            "created_at",
        ],
        "search_cols": ["transaction_id", "description", "reference_id", "transaction_type"],
        "status_col": "status",
    },
    "knowledge_documents": {
        "model": KnowledgeDocument,
        "label": "Knowledge Documents",
        "description": "Uploaded and indexed RAG policy documents.",
        "id_col": "document_id",
        "columns": [
            "document_id",
            "title",
            "filename",
            "category",
            "file_type",
            "file_size_bytes",
            "status",
            "chunk_count",
            "embedding_model",
            "uploaded_by",
            "updated_at",
        ],
        "search_cols": ["document_id", "title", "filename", "category"],
        "status_col": "status",
    },
    "document_chunks": {
        "model": DocumentChunk,
        "label": "Document Chunks",
        "description": "Section-aware chunks stored in pgvector (raw vectors hidden).",
        "id_col": "chunk_id",
        "columns": ["chunk_id", "document_id", "chunk_index", "section_title", "content", "created_at"],
        "search_cols": ["chunk_id", "document_id", "section_title", "content"],
        "status_col": None,
    },
    "refund_requests": {
        "model": RefundRequest,
        "label": "Refund Requests",
        "description": "Customer refund requests linked to cases and transactions.",
        "id_col": "refund_request_id",
        "columns": [
            "refund_request_id",
            "case_id",
            "customer_id",
            "transaction_id",
            "amount",
            "currency",
            "eligibility_status",
            "status",
            "execution_mode",
            "reviewed_by",
            "created_at",
            "decided_at",
        ],
        "search_cols": ["refund_request_id", "case_id", "customer_id", "transaction_id", "reason"],
        "status_col": "status",
    },
    "ai_recommendations": {
        "model": AiRecommendation,
        "label": "AI Recommendations",
        "description": "Persisted internal AI Agent recommendations with facts vs. claims.",
        "id_col": "recommendation_id",
        "columns": [
            "recommendation_id",
            "case_id",
            "refund_request_id",
            "recommendation_type",
            "recommended_action",
            "confidence",
            "model_used",
            "status",
            "reviewed_by",
            "created_at",
        ],
        "search_cols": ["recommendation_id", "case_id", "recommendation_type", "reasoning"],
        "status_col": "status",
    },
    "notifications": {
        "model": Notification,
        "label": "Notifications",
        "description": "Persisted user notifications for replies and status updates.",
        "id_col": "notification_id",
        "columns": ["notification_id", "user_id", "case_id", "title", "notification_type", "is_read", "created_at"],
        "search_cols": ["notification_id", "user_id", "case_id", "title", "message"],
        "status_col": "notification_type",
    },
    "payment_webhook_events": {
        "model": PaymentWebhookEvent,
        "label": "Payment Webhooks",
        "description": "Verified provider webhook events (idempotent).",
        "id_col": "event_id",
        "columns": ["event_id", "provider", "event_type", "signature_verified", "processed", "created_at"],
        "search_cols": ["event_id", "provider", "event_type"],
        "status_col": "provider",
    },
    "approvals": {
        "model": Approval,
        "label": "Approvals",
        "description": "Human-in-the-loop refund and escalation approval requests.",
        "id_col": "approval_id",
        "columns": [
            "approval_id",
            "case_id",
            "action_type",
            "proposed_amount",
            "status",
            "reviewer",
            "reviewer_comments",
            "created_at",
            "decided_at",
        ],
        "search_cols": ["approval_id", "case_id", "action_type", "reviewer"],
        "status_col": "status",
    },
    "action_executions": {
        "model": ActionExecution,
        "label": "Action Executions",
        "description": "Executed (simulated) refund/support action records.",
        "id_col": "action_id",
        "columns": [
            "action_id",
            "case_id",
            "action_type",
            "amount",
            "execution_mode",
            "status",
            "verified",
            "executed_by",
            "created_at",
        ],
        "search_cols": ["action_id", "case_id", "action_type", "executed_by"],
        "status_col": "status",
    },
    "workflow_events": {
        "model": WorkflowEvent,
        "label": "Workflow Events",
        "description": "LangGraph stage-by-stage execution traces.",
        "id_col": "id",
        "columns": ["id", "case_id", "stage", "status", "summary", "created_at"],
        "search_cols": ["case_id", "stage", "summary"],
        "status_col": "status",
    },
    "audit_events": {
        "model": AuditEvent,
        "label": "Audit Events",
        "description": "Immutable security and operational audit log.",
        "id_col": "id",
        "columns": ["id", "case_id", "actor", "actor_role", "event_type", "created_at"],
        "search_cols": ["case_id", "actor", "event_type", "details_json"],
        "status_col": "event_type",
    },
}


def _serialize_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return val


def _row_to_dict(obj: Any, columns: list[str], table_name: str, full: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for col in columns:
        val = _serialize_value(getattr(obj, col, None))
        if not full and isinstance(val, str) and len(val) > 160:
            val = val[:160].strip() + "..."
        out[col] = val
    if table_name == "document_chunks":
        emb = getattr(obj, "embedding", None)
        out["embedding_dims"] = len(emb) if emb is not None else 0
    return out


def list_explorer_tables(db: Session) -> list[ExplorerTableSummary]:
    summaries: list[ExplorerTableSummary] = []
    for name, cfg in TABLE_REGISTRY.items():
        model = cfg["model"]
        count = int(db.scalar(select(func.count()).select_from(model)) or 0)
        summaries.append(
            ExplorerTableSummary(
                table_name=name,
                label=cfg["label"],
                description=cfg["description"],
                row_count=count,
                is_empty=(count == 0),
                has_status=(cfg["status_col"] is not None),
            )
        )
    return summaries


def query_explorer_table(
    db: Session,
    table_name: str,
    *,
    search: str | None = None,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> ExplorerTablePage:
    if table_name not in TABLE_REGISTRY:
        raise NotFoundError(f"Unknown table '{table_name}'.")
    cfg = TABLE_REGISTRY[table_name]
    model = cfg["model"]
    columns = list(cfg["columns"])
    status_col_name = cfg["status_col"]

    stmt = select(model)
    count_stmt = select(func.count()).select_from(model)

    if status_filter and status_col_name:
        col_attr = getattr(model, status_col_name)
        stmt = stmt.where(col_attr == status_filter)
        count_stmt = count_stmt.where(col_attr == status_filter)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        clauses = [
            cast(getattr(model, col_name), String).ilike(pattern)
            for col_name in cfg["search_cols"]
        ]
        stmt = stmt.where(or_(*clauses))
        count_stmt = count_stmt.where(or_(*clauses))

    total_count = int(db.scalar(count_stmt) or 0)
    total_pages = max(1, math.ceil(total_count / page_size)) if total_count else 1
    safe_page = min(max(page, 1), total_pages)

    order_col = getattr(model, "created_at", None) or getattr(model, "id")
    stmt = (
        stmt.order_by(order_col.desc(), model.id.desc())
        .offset((safe_page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.scalars(stmt).all())

    available_statuses: list[str] = []
    if status_col_name:
        col_attr = getattr(model, status_col_name)
        rows = db.execute(select(col_attr).distinct().where(col_attr.is_not(None))).all()
        available_statuses = sorted(str(r[0]) for r in rows)

    display_cols = columns + (["embedding_dims"] if table_name == "document_chunks" else [])
    return ExplorerTablePage(
        table_name=table_name,
        label=cfg["label"],
        columns=display_cols,
        rows=[_row_to_dict(item, columns, table_name, full=False) for item in items],
        total_count=total_count,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        available_statuses=available_statuses,
    )


def get_explorer_record(
    db: Session,
    table_name: str,
    record_id: str,
) -> ExplorerRecordDetail:
    if table_name not in TABLE_REGISTRY:
        raise NotFoundError(f"Unknown table '{table_name}'.")
    cfg = TABLE_REGISTRY[table_name]
    model = cfg["model"]
    id_col_name = cfg["id_col"]
    id_col = getattr(model, id_col_name)

    lookup_val: Any = record_id
    if id_col_name == "id":
        try:
            lookup_val = int(record_id)
        except ValueError as exc:
            raise NotFoundError(f"Invalid record ID '{record_id}'.") from exc

    obj = db.scalar(select(model).where(id_col == lookup_val))
    if obj is None:
        raise NotFoundError(f"Record '{record_id}' not found in '{table_name}'.")

    # Add safe extra detail fields (never secrets/password hashes/raw vectors)
    detail_cols = list(cfg["columns"])
    for extra in ("message", "reason", "investigation_summary", "resolution_note", "final_response", "raw_content", "error_message", "metadata_json", "details_json", "evidence_json", "result_json"):
        if hasattr(obj, extra) and extra not in detail_cols:
            detail_cols.append(extra)

    record = _row_to_dict(obj, detail_cols, table_name, full=True)
    # Pretty-parse JSON text fields for clean inspection
    for key in ("metadata_json", "details_json", "evidence_json", "result_json"):
        if key in record and isinstance(record[key], str):
            try:
                record[key] = json.loads(record[key])
            except (json.JSONDecodeError, TypeError):
                pass

    relationships: dict[str, Any] = {}
    if table_name == "customers":
        relationships["case_count"] = int(
            db.scalar(select(func.count(SupportCase.id)).where(SupportCase.customer_id == obj.customer_id)) or 0
        )
        relationships["transaction_count"] = int(
            db.scalar(select(func.count(Transaction.id)).where(Transaction.customer_db_id == obj.id)) or 0
        )
        relationships["conversation_count"] = int(
            db.scalar(select(func.count(Conversation.id)).where(Conversation.customer_id == obj.customer_id)) or 0
        )
    elif table_name == "support_cases":
        relationships["message_count"] = (
            int(db.scalar(select(func.count(Message.id)).where(Message.conversation_id == obj.conversation_id)) or 0)
            if obj.conversation_id
            else 0
        )
        relationships["approval_count"] = int(
            db.scalar(select(func.count(Approval.id)).where(Approval.case_id == obj.case_id)) or 0
        )
        relationships["execution_count"] = int(
            db.scalar(select(func.count(ActionExecution.id)).where(ActionExecution.case_id == obj.case_id)) or 0
        )
    elif table_name == "knowledge_documents":
        relationships["chunk_count"] = int(
            db.scalar(select(func.count(DocumentChunk.id)).where(DocumentChunk.document_id == obj.document_id)) or 0
        )

    return ExplorerRecordDetail(
        table_name=table_name,
        record_id=str(record_id),
        record=record,
        relationships=relationships,
    )
