"""Read-only support investigation tools reused by the LangGraph workflow."""

from sqlalchemy.orm import Session

from app.rag.retriever import search_knowledge_base
from app.repositories.customer_repo import (
    get_customer_by_id,
    get_transactions_by_customer_id,
)
from app.repositories.support_repo import list_support_cases


def lookup_customer_record(db: Session, customer_id: str) -> dict | None:
    customer = get_customer_by_id(db, customer_id)
    if customer is None:
        return None
    return {
        "customer_id": customer.customer_id,
        "name": customer.name,
        "email": customer.email,
        "plan": customer.plan,
        "status": customer.status,
    }


def lookup_customer_transactions(db: Session, customer_id: str) -> list[dict]:
    txs = get_transactions_by_customer_id(db, customer_id)
    return [
        {
            "transaction_id": tx.transaction_id,
            "customer_id": customer_id,
            "amount": float(tx.amount),
            "currency": tx.currency,
            "transaction_type": tx.transaction_type,
            "description": tx.description,
            "payment_method": tx.payment_method,
            "status": tx.status,
            "reference_id": tx.reference_id,
            "created_at": tx.created_at.isoformat() if tx.created_at else None,
        }
        for tx in txs
    ]


def lookup_recent_cases(db: Session, customer_id: str, limit: int = 5) -> list[dict]:
    cases = list_support_cases(db, customer_id=customer_id, limit=limit)
    return [
        {
            "case_id": c.case_id,
            "title": c.title,
            "issue_category": c.issue_category,
            "status": c.status,
            "action": c.action,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in cases
    ]


def lookup_relevant_policies(db: Session, query: str, limit: int = 4) -> list[dict]:
    return search_knowledge_base(db, query, limit=limit)
