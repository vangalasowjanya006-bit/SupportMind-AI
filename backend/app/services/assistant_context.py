"""Live, customer-scoped case awareness for the Customer AI Assistant.

Reads strictly from the authenticated customer's PostgreSQL records:
- Support cases, statuses, admin decisions, resolution notes
- Customer & admin messages (NEVER internal AI analysis or internal admin notes)
- Relevant filtered transactions (verifying whether any refund is actually credited vs pending)
"""

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Loan, LoanRepayment, Message, SupportCase
from app.repositories.customer_repo import get_transactions_by_customer_id
from app.repositories.support_repo import list_support_cases
from app.services.recommendation_service import _classify_domain, filter_relevant_transactions

CUSTOMER_STATUS_LABELS: dict[str, str] = {
    "open": "Submitted",
    "under_review": "Under Review",
    "awaiting_approval": "Under Review",
    "waiting_for_customer": "Waiting for Your Response",
    "in_progress": "In Progress",
    "escalated": "Escalated",
    "resolved": "Resolved",
    "closed": "Closed",
}

CASE_QUERY_HINTS = (
    "case", "ticket", "status", "update", "progress", "resolved", "approved", "rejected",
    "declined", "credited", "received", "refund", "duplicate", "charged twice", "debited twice",
    "what should i do", "what do i need", "more information", "waiting", "under review",
    "escalat", "decision", "happened", "still pending", "when will", "has my", "is my",
    "my complaint", "my request", "my dispute", "fin-case", "case-", "fin-tx-", "utr",
)


def _format_customer_status(status: str) -> str:
    return CUSTOMER_STATUS_LABELS.get((status or "").lower(), status.replace("_", " ").title())


def _is_case_followup_query(message: str, cases: list[dict[str, Any]], prev_case_id: str | None) -> bool:
    if not cases:
        return False
    m = message.lower().strip()
    if re.search(r"(?:fin-case-|case-|fin-tx-|utr)[a-z0-9-]+", m, flags=re.IGNORECASE):
        return True
    if any(h in m for h in CASE_QUERY_HINTS):
        return True
    if prev_case_id and len(m.split()) <= 12:
        return True
    return False


def build_customer_case_snapshot(db: Session, customer_id: str) -> list[dict[str, Any]]:
    cases = list_support_cases(db, customer_id=customer_id, limit=25)
    if not cases:
        return []

    raw_txs = [
        {
            "transaction_id": tx.transaction_id,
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
        for tx in get_transactions_by_customer_id(db, customer_id)
    ]

    snapshot: list[dict[str, Any]] = []
    for c in cases:
        domain = _classify_domain(c)
        relevant_txs = filter_relevant_transactions(c, raw_txs)

        msgs: list[Message] = []
        if c.conversation_id:
            msgs = list(
                db.scalars(
                    select(Message)
                    .where(
                        Message.conversation_id == c.conversation_id,
                        Message.sender_role.in_(["customer", "admin"]),
                    )
                    .order_by(Message.created_at.desc(), Message.id.desc())
                    .limit(6)
                ).all()
            )
        latest_admin_msg = next((m.content for m in msgs if m.sender_role == "admin"), None)
        latest_customer_msg = next((m.content for m in msgs if m.sender_role == "customer"), None)

        loans: list[dict[str, Any]] = []
        repayments: list[dict[str, Any]] = []
        if domain == "loan_emi":
            loans = [
                {
                    "loan_id": l.loan_id,
                    "loan_type": l.loan_type,
                    "emi_amount": float(l.emi_amount),
                    "outstanding_amount": float(l.outstanding_amount),
                    "next_due_date": l.next_due_date,
                    "status": l.status,
                }
                for l in db.scalars(select(Loan).where(Loan.customer_id == customer_id)).all()
            ]
            repayments = [
                {
                    "installment_number": r.installment_number,
                    "amount": float(r.amount),
                    "status": r.status,
                    "due_date": r.due_date,
                    "transaction_id": r.transaction_id,
                }
                for r in db.scalars(
                    select(LoanRepayment)
                    .where(LoanRepayment.customer_id == customer_id)
                    .order_by(LoanRepayment.installment_number.asc())
                ).all()
            ]

        snapshot.append(
            {
                "case_id": c.case_id,
                "title": c.title,
                "message": c.message,
                "issue_category": c.issue_category,
                "issue_type": c.issue_type,
                "domain": domain,
                "status": c.status,
                "customer_status": _format_customer_status(c.status),
                "admin_decision": c.admin_decision,
                "resolution_note": c.resolution_note,
                "transaction_id": c.transaction_id,
                "latest_admin_message": latest_admin_msg,
                "latest_customer_message": latest_customer_msg,
                "transactions": relevant_txs,
                "loans": loans,
                "repayments": repayments,
            }
        )
    return snapshot


def _match_cases(
    cases: list[dict[str, Any]], message: str, prev_case_id: str | None
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    msg = message.lower()

    # 1. Exact Case ID mentioned
    for c in cases:
        if c["case_id"].lower() in msg:
            return c, []

    # 2. Transaction ID or UTR mentioned
    for c in cases:
        if c.get("transaction_id") and c["transaction_id"].lower() in msg:
            return c, []
        for tx in c.get("transactions", []):
            tid = (tx.get("transaction_id") or "").lower()
            ref = (tx.get("reference_id") or "").lower()
            if (tid and tid in msg) or (ref and ref in msg):
                return c, []

    # 3. Keyword overlap with case topic/title/category/merchant
    topic_hits: list[tuple[int, dict[str, Any]]] = []
    keyword_groups = {
        "duplicate": ("duplicate", "charged twice", "debited twice", "double"),
        "refund": ("refund", "reversal", "credit", "credited", "apex"),
        "upi": ("upi", "quickcart", "timeout"),
        "loan_emi": ("loan", "emi", "installment", "repayment"),
        "security_fraud": ("unauthorized", "unrecognized", "suspicious", "fraud", "imps", "phishing", "scam"),
        "account_auth": ("login", "password", "2fa", "authenticator", "locked", "access"),
    }
    for c in cases:
        score = 0
        hay = f"{c['title']} {c['issue_category']} {c.get('issue_type') or ''} {c['message']}".lower()
        for dom, words in keyword_groups.items():
            if c["domain"] == dom and any(w in msg for w in words):
                score += 3
        for tok in re.findall(r"[a-z]{4,}", msg):
            if tok in hay and tok not in {"have", "what", "with", "that", "this", "from", "about", "your", "been", "please", "status", "case", "update", "still"}:
                score += 1
        if score > 0:
            topic_hits.append((score, c))

    if topic_hits:
        topic_hits.sort(key=lambda x: x[0], reverse=True)
        top_score = topic_hits[0][0]
        top_matches = [c for s, c in topic_hits if s == top_score]
        if len(top_matches) == 1:
            return top_matches[0], []
        # Prefer previously discussed case among ties
        if prev_case_id:
            for m in top_matches:
                if m["case_id"] == prev_case_id:
                    return m, []
        return None, top_matches

    # 4. Single case on file → automatically contextualize
    if len(cases) == 1:
        return cases[0], []

    # 5. Previous conversation's linked case if question is a direct short follow-up
    if prev_case_id and any(w in msg for w in ("it", "that", "this", "credited", "refund", "approved", "what do i", "next")):
        for c in cases:
            if c["case_id"] == prev_case_id:
                return c, []

    # 6. Multiple cases and genuinely ambiguous
    return None, cases[:5]


def _refund_credit_status(transactions: list[dict[str, Any]]) -> tuple[str, dict[str, Any] | None]:
    """Check whether a verified refund credit entry actually exists in the customer's ledger."""
    refund_rows = [
        t
        for t in transactions
        if "refund" in str(t.get("transaction_type") or "").lower()
        or "reversal" in str(t.get("transaction_type") or "").lower()
    ]
    for r in refund_rows:
        if str(r.get("status") or "").lower() in {"successful", "completed"}:
            return "credited", r
    for r in refund_rows:
        if str(r.get("status") or "").lower() == "pending":
            return "pending", r
    return "none", None


def maybe_compose_case_aware_reply(
    db: Session,
    *,
    customer_id: str,
    message: str,
    prev_case_id: str | None = None,
) -> dict[str, Any] | None:
    """Return a grounded, customer-friendly reply if the message refers to existing support case(s)."""
    cases = build_customer_case_snapshot(db, customer_id)
    if not _is_case_followup_query(message, cases, prev_case_id):
        return None

    matched, ambiguous = _match_cases(cases, message, prev_case_id)

    if ambiguous:
        lines = [
            f"- **{c['case_id']}** — {c['title']} ({c['customer_status']})"
            for c in ambiguous
        ]
        return {
            "reply": (
                "I see a few support cases on your account. Which one are you asking about?\n\n"
                + "\n".join(lines)
                + "\n\nJust mention the Case ID or topic (for example, *duplicate payment* or *refund*), and I'll share the latest verified update."
            ),
            "issue_category": "Case Status",
            "linked_case_id": None,
            "suggested_actions": [f"Ask about {c['case_id']}" for c in ambiguous[:3]],
        }

    if not matched:
        return None

    cid = matched["case_id"]
    title = matched["title"]
    status = (matched["status"] or "").lower()
    c_status = matched["customer_status"]
    decision = (matched.get("admin_decision") or "").lower()
    res_note = (matched.get("resolution_note") or "").strip()
    admin_msg = (matched.get("latest_admin_message") or "").strip()
    txs = matched.get("transactions") or []
    refund_state, refund_tx = _refund_credit_status(txs)
    domain = matched["domain"]

    def _refund_sentence() -> str:
        if refund_state == "credited" and refund_tx:
            return (
                f" Our records also confirm that refund **{refund_tx['transaction_id']}** "
                f"({refund_tx.get('currency', 'INR')} {refund_tx['amount']:,.2f}) has been **credited**."
            )
        if refund_state == "pending" and refund_tx:
            return (
                f" Our records show refund **{refund_tx['transaction_id']}** "
                f"({refund_tx.get('currency', 'INR')} {refund_tx['amount']:,.2f}) is currently **pending settlement** "
                "— it has not been credited to your account yet."
            )
        if domain in {"duplicate", "refund"} or "refund" in message.lower() or "credit" in message.lower():
            return (
                " Please note that approval does not necessarily mean the refund has already been credited "
                "to your account. I do not see a completed refund credit entry in your account ledger yet."
            )
        return ""

    if status in {"resolved", "closed"}:
        if decision == "approved" and (domain in {"duplicate", "refund"} or "refund" in message.lower() or "credit" in message.lower()):
            reply = (
                f"Your {matched['issue_category'].lower()} complaint (**{cid}** — *{title}*) has been reviewed and approved by our support team. "
                f"The case is now **{c_status}**.{_refund_sentence()}"
            )
            if res_note:
                reply += f"\n\nResolution summary: {res_note}"
        elif decision == "rejected":
            reply = (
                f"Your support case (**{cid}** — *{title}*) has been reviewed and is now **{c_status}**. "
                "Our support team did not approve the requested action."
            )
            if res_note:
                reply += f"\n\nReason provided: {res_note}"
            reply += "\n\nIf you have new supporting evidence or a separate issue, please raise a new support case."
        else:
            reply = f"Your support case (**{cid}** — *{title}*) is **{c_status}**."
            if res_note:
                reply += f"\n\nResolution summary: {res_note}"
            if refund_state != "none" or "credit" in message.lower():
                reply += _refund_sentence()
            reply += "\n\nBecause this case is resolved, its message thread is read-only. Feel free to submit a new case if you need help with anything else."
        actions = ["Raise a new support case"]

    elif status == "waiting_for_customer":
        reply = (
            f"Your support case (**{cid}** — *{title}*) is currently **Waiting for Your Response**. "
            "Our support team needs a bit more information before making a final decision."
        )
        if admin_msg:
            reply += f"\n\nWhat they asked: *\"{admin_msg}\"*"
        reply += f"\n\nYou can reply directly inside **My Support Cases → {cid}** so our team can continue reviewing your request."
        actions = [f"Open {cid} and reply"]

    elif status == "escalated":
        reply = (
            f"Your support case (**{cid}** — *{title}*) has been **Escalated** for specialist review. "
            "No final decision or closure has been made yet—our team is still investigating."
        )
        if domain == "security_fraud":
            reply += (
                " For your safety, please keep affected cards or payment channels restricted until the review completes, "
                "and never share your OTP, PIN, or password."
            )
        actions = [f"Check {cid} updates"]

    else:  # open, under_review, awaiting_approval, in_progress
        if status == "open":
            reply = f"Your support case (**{cid}** — *{title}*) has been **Submitted** and is awaiting review by our support team."
        elif status == "in_progress":
            reply = f"Your support case (**{cid}** — *{title}*) is currently **In Progress** with our support team."
        else:
            reply = f"Your support case (**{cid}** — *{title}*) is currently **Under Review** by our support team. No final decision has been made yet."

        if refund_state == "pending" and refund_tx:
            reply += (
                f" Our records show refund **{refund_tx['transaction_id']}** "
                f"({refund_tx.get('currency', 'INR')} {refund_tx['amount']:,.2f}) is **pending settlement** "
                "and has not been credited yet."
            )
        elif refund_state == "credited" and refund_tx:
            reply += (
                f" Our records show refund **{refund_tx['transaction_id']}** "
                f"({refund_tx.get('currency', 'INR')} {refund_tx['amount']:,.2f}) is already **credited**."
            )
        elif domain == "duplicate" and len([t for t in txs if str(t.get("status") or "").lower() in {"successful", "completed"}]) >= 2:
            reply += " We have both matching payment records on file for our team's review, and we'll notify you as soon as a decision is finalized."
        elif domain == "loan_emi" and matched.get("loans"):
            ln = matched["loans"][0]
            reply += f" Your linked loan **{ln['loan_id']}** ({ln['loan_type']}, EMI INR {ln['emi_amount']:,.2f}) is on file for review."
        actions = [f"View {cid} status"]

    return {
        "reply": reply,
        "issue_category": matched["issue_category"],
        "linked_case_id": cid,
        "suggested_actions": actions,
    }
