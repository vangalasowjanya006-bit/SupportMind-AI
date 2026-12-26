"""FastMCP read-only customer-support investigation server.

Sensitive or mutating operations (such as refunds) are strictly kept behind
the protected FastAPI backend and deterministic validation / approval layer.
"""

from fastmcp import FastMCP

from app.database.session import SessionLocal
from app.rag.retriever import search_knowledge_base
from app.repositories.customer_repo import (
    get_customer_by_id,
    get_transactions_by_customer_id,
)
from app.repositories.support_repo import get_support_case

mcp = FastMCP(
    "Enterprise Agentic Support",
    instructions=(
        "Read-only customer-support investigation tools. "
        "Refunds and mutating actions must go through the protected FastAPI approval workflow."
    ),
)


@mcp.tool
def customer_lookup(customer_id: str) -> dict:
    """Look up a customer record by customer_id (read-only)."""
    db = SessionLocal()
    try:
        customer = get_customer_by_id(db, customer_id)
        if customer is None:
            return {"found": False, "customer_id": customer_id}
        return {
            "found": True,
            "customer_id": customer.customer_id,
            "name": customer.name,
            "email": customer.email,
            "plan": customer.plan,
            "status": customer.status,
        }
    finally:
        db.close()


@mcp.tool
def transaction_lookup(customer_id: str) -> list[dict]:
    """Retrieve transaction history for a customer_id (read-only)."""
    db = SessionLocal()
    try:
        customer = get_customer_by_id(db, customer_id)
        if customer is None:
            return []
        transactions = get_transactions_by_customer_id(db, customer_id)
        return [
            {
                "transaction_id": tx.transaction_id,
                "customer_id": customer.customer_id,
                "amount": float(tx.amount),
                "currency": tx.currency,
                "transaction_type": tx.transaction_type,
                "description": tx.description,
                "payment_method": tx.payment_method,
                "status": tx.status,
                "created_at": tx.created_at.isoformat() if tx.created_at else None,
            }
            for tx in transactions
        ]
    finally:
        db.close()


@mcp.tool
def policy_search(query: str, limit: int = 4) -> list[dict]:
    """Search indexed company policy documents using RAG semantic retrieval (read-only)."""
    db = SessionLocal()
    try:
        return search_knowledge_base(db, query, limit=min(max(limit, 1), 10))
    finally:
        db.close()


@mcp.tool
def support_case_lookup(case_id: str) -> dict:
    """Look up a support case summary by case_id (read-only)."""
    db = SessionLocal()
    try:
        case = get_support_case(db, case_id)
        if case is None:
            return {"found": False, "case_id": case_id}
        return {
            "found": True,
            "case_id": case.case_id,
            "customer_id": case.customer_id,
            "title": case.title,
            "issue_category": case.issue_category,
            "status": case.status,
            "priority": case.priority,
            "action": case.action,
            "refund_amount": float(case.refund_amount) if case.refund_amount is not None else None,
            "requires_approval": case.requires_approval,
            "investigation_summary": case.investigation_summary,
            "created_at": case.created_at.isoformat() if case.created_at else None,
        }
    finally:
        db.close()


if __name__ == "__main__":
    mcp.run()
