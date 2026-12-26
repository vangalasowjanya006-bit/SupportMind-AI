"""Persisted AI recommendations for admins (clearly separates verified facts from claims).

Strictly domain-aware: NEVER injects irrelevant payment/transaction warnings
for login, account access, technical, delivery, security, product, or general complaints.
"""

from datetime import datetime, timezone
import json
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import AiRecommendation, SupportCase, User
from app.repositories.support_repo import add_audit_event
from app.schemas.operations import AiRecommendationResponse


def _loads_list(raw: str | None) -> list:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


import re


def _classify_domain(case: SupportCase) -> str:
    combined = f"{case.issue_category or ''} {case.issue_type or ''} {case.title or ''} {case.message or ''}".lower()
    if any(k in combined for k in ("unauthorized", "unrecognized", "fraud", "suspicious", "phishing", "scam", "account takeover")):
        return "security_fraud"
    if any(k in combined for k in ("duplicate", "charged twice", "debited twice", "double charge")):
        return "duplicate"
    if any(k in combined for k in ("refund", "reversal", "money back")):
        return "refund"
    if any(k in combined for k in ("loan", "emi", "repayment", "installment", "foreclosure")):
        return "loan_emi"
    if any(k in combined for k in ("upi", "utr", "qr merchant")):
        return "upi"
    if any(k in combined for k in ("login", "password", "auth", "account access", "account locked", "mfa", "two-factor", "sso", "recovery", "suspended", "registration", "kyc")):
        return "account_auth"
    if any(k in combined for k in ("billing", "invoice", "charge", "payment", "subscription", "renewal", "neft", "imps", "rtgs", "card", "atm", "debit", "transfer", "balance", "transaction")):
        return "transaction"
    if any(k in combined for k in ("security", "privacy", "vulnerability", "data access", "data deletion")):
        return "security_fraud"
    if any(k in combined for k in ("delivery", "order", "shipment", "tracking", "damaged", "missing order")):
        return "delivery"
    if any(k in combined for k in ("technical", "server", "api", "browser", "mobile", "performance", "bug", "error", "integration", "sync", "loading", "outage")):
        return "technical"
    if any(k in combined for k in ("product", "service", "feature", "configuration", "usage", "quality", "defect")):
        return "product"
    return "general"


def filter_relevant_transactions(case: SupportCase, transactions: list[dict]) -> list[dict]:
    """Return ONLY transactions relevant to the specific complaint (never dump unrelated rows)."""
    domain = _classify_domain(case)
    if domain in {"account_auth", "technical", "delivery", "product", "general"}:
        return []
    if not transactions:
        return []

    text = f"{case.title or ''} {case.message or ''} {case.transaction_id or ''}"
    mentioned_ids = set(re.findall(r"(?:FIN-TX-|TX-)[A-Z0-9-]+", text, flags=re.IGNORECASE))
    mentioned_utrs = set(re.findall(r"UTR[A-Z0-9-]+", text, flags=re.IGNORECASE))
    if case.transaction_id:
        mentioned_ids.add(case.transaction_id)

    def _matches_seed(tx: dict) -> bool:
        tid = str(tx.get("transaction_id") or "")
        ref = str(tx.get("reference_id") or "")
        rel = str(tx.get("related_reference") or "")
        if tid and any(tid.lower() == m.lower() for m in mentioned_ids):
            return True
        if ref and any(ref.lower() == u.lower() for u in mentioned_utrs):
            return True
        if rel and any(rel.lower() == u.lower() for u in mentioned_utrs):
            return True
        return False

    seed_txs = [tx for tx in transactions if _matches_seed(tx)]
    # Expand via related_reference / reference_id linkage (e.g. refund <-> original, dup1 <-> dup2)
    linked_refs: set[str] = set()
    for tx in seed_txs:
        if tx.get("reference_id"):
            linked_refs.add(str(tx["reference_id"]).lower())
        if tx.get("related_reference"):
            linked_refs.add(str(tx["related_reference"]).lower())

    def _pick_unique(items: list[dict], limit: int = 6) -> list[dict]:
        seen: set[str] = set()
        out: list[dict] = []
        for it in items:
            tid = str(it.get("transaction_id") or "")
            if tid and tid not in seen:
                seen.add(tid)
                out.append(it)
            if len(out) >= limit:
                break
        return out

    linked_txs = [
        tx
        for tx in transactions
        if (tx.get("reference_id") and str(tx["reference_id"]).lower() in linked_refs)
        or (tx.get("related_reference") and str(tx["related_reference"]).lower() in linked_refs)
    ]

    if domain == "duplicate":
        # Add any matching (amount, merchant, type) pairs even if not linked by ref
        seed_sigs = {
            (round(float(t.get("amount") or 0), 2), str(t.get("merchant_or_beneficiary") or "").lower(), str(t.get("transaction_type") or "").lower())
            for t in seed_txs
        }
        dup_matches = [
            tx
            for tx in transactions
            if (round(float(tx.get("amount") or 0), 2), str(tx.get("merchant_or_beneficiary") or "").lower(), str(tx.get("transaction_type") or "").lower()) in seed_sigs
        ] if seed_sigs else []
        if not dup_matches:
            counts: dict[tuple, list[dict]] = {}
            for tx in transactions:
                sig = (round(float(tx.get("amount") or 0), 2), str(tx.get("merchant_or_beneficiary") or "").lower(), str(tx.get("transaction_type") or "").lower())
                counts.setdefault(sig, []).append(tx)
            for grp in counts.values():
                if len(grp) >= 2:
                    dup_matches.extend(grp)
        return _pick_unique(seed_txs + linked_txs + dup_matches, limit=6)

    if domain == "refund":
        refund_rows = [
            tx
            for tx in transactions
            if "refund" in str(tx.get("transaction_type") or "").lower()
            or "reversal" in str(tx.get("transaction_type") or "").lower()
            or "refund" in str(tx.get("description") or "").lower()
        ]
        # Also pull original purchase by related_reference of any refund row
        refund_rels = {str(t.get("related_reference") or "").lower() for t in refund_rows if t.get("related_reference")}
        orig_matches = [
            tx for tx in transactions if tx.get("reference_id") and str(tx["reference_id"]).lower() in refund_rels
        ]
        return _pick_unique(seed_txs + linked_txs + refund_rows + orig_matches, limit=6)

    if domain == "upi":
        upi_rows = [
            tx
            for tx in transactions
            if "upi" in str(tx.get("transaction_type") or "").lower()
            or "upi" in str(tx.get("payment_method") or "").lower()
        ]
        # Prioritize failed/pending UPI rows if no explicit seed tx
        if seed_txs:
            return _pick_unique(seed_txs + linked_txs, limit=5)
        failed_or_pending = [t for t in upi_rows if str(t.get("status") or "").lower() in {"failed", "pending"}]
        return _pick_unique(failed_or_pending or upi_rows, limit=5)

    if domain == "loan_emi":
        emi_rows = [
            tx
            for tx in transactions
            if any(k in f"{tx.get('transaction_type') or ''} {tx.get('description') or ''} {tx.get('merchant_or_beneficiary') or ''}".lower() for k in ("emi", "loan", "repayment"))
        ]
        return _pick_unique(seed_txs + linked_txs + emi_rows, limit=6)

    if domain == "security_fraud":
        flagged = [
            tx
            for tx in transactions
            if "unknown" in str(tx.get("merchant_or_beneficiary") or "").lower()
            or "unrecognized" in str(tx.get("description") or "").lower()
        ]
        return _pick_unique(seed_txs + linked_txs + flagged, limit=4)

    # Generic financial transaction case: only explicit seed + linked rows (or failed/pending max 4)
    if seed_txs:
        return _pick_unique(seed_txs + linked_txs, limit=5)
    notable = [t for t in transactions if str(t.get("status") or "").lower() in {"failed", "pending"}]
    return _pick_unique(notable or transactions, limit=4)


def filter_relevant_policies(case: SupportCase, policies: list[dict]) -> list[dict]:
    """Keep only policy references genuinely relevant to the case domain."""
    if not policies:
        return []
    domain = _classify_domain(case)
    domain_keywords: dict[str, tuple[str, ...]] = {
        "upi": ("upi", "payment", "transaction", "support"),
        "refund": ("refund", "transaction", "billing", "support"),
        "duplicate": ("refund", "duplicate", "transaction", "billing"),
        "loan_emi": ("loan", "emi", "support"),
        "security_fraud": ("fraud", "dispute", "security", "escalation"),
        "account_auth": ("security", "account", "login", "support"),
        "transaction": ("transaction", "payment", "upi", "refund", "billing"),
        "technical": ("technical", "support", "escalation"),
    }
    kws = domain_keywords.get(domain)
    if not kws:
        return policies[:3]
    matched = [
        p
        for p in policies
        if any(k in f"{p.get('title') or ''} {p.get('category') or ''}".lower() for k in kws)
    ]
    return (matched or policies)[:3]


def map_action_to_recommendation_type(action: str, requires_approval: bool) -> str:
    if action == "refund":
        return "recommend_approval" if not requires_approval else "escalate_for_human_review"
    if action == "request_more_information":
        return "request_more_information"
    if action == "escalate":
        return "escalate_for_human_review"
    if action in {"explain_billing", "no_action", "troubleshoot", "account_guidance"}:
        return "no_action_required"
    return "escalate_for_human_review"


def build_facts_and_claims(
    *,
    case: SupportCase,
    customer: dict | None,
    transactions: list[dict],
    analysis: dict,
    policies: list[dict],
    loans: list[dict] | None = None,
    repayments: list[dict] | None = None,
) -> tuple[list[str], list[str], list[str]]:
    domain = _classify_domain(case)
    facts: list[str] = []
    claims: list[str] = [f"Customer statement: \"{case.message[:240]}\""]
    missing: list[str] = []

    if customer:
        extra = ""
        if customer.get("account_type"):
            extra += f", account={customer['account_type']}"
        if customer.get("kyc_status"):
            extra += f", KYC={customer['kyc_status']}"
        facts.append(
            f"Verified customer profile {customer['customer_id']} ({customer['name']}, status={customer['status']}{extra})."
        )
    else:
        missing.append("No matching verified customer record was found in PostgreSQL.")

    if domain in {"upi", "refund", "duplicate", "transaction"}:
        if transactions:
            for tx in transactions[:4]:
                cur = tx.get("currency") or "INR"
                amt = float(tx.get("amount") or 0)
                ref = tx.get("reference_id") or "—"
                merch = tx.get("merchant_or_beneficiary") or ""
                merch_part = f", merchant={merch}" if merch else ""
                rel_part = f", linked_ref={tx['related_reference']}" if tx.get("related_reference") else ""
                facts.append(
                    f"Transaction {tx['transaction_id']} ({tx.get('transaction_type', 'Txn')}, {cur} {amt:,.2f}, "
                    f"status={tx.get('status')}, UTR/ref={ref}{rel_part}{merch_part})."
                )
            if domain == "duplicate":
                succ_dups = [t for t in transactions if str(t.get("status") or "").lower() in {"successful", "completed"}]
                if len(succ_dups) >= 2:
                    facts.append(
                        f"Found {len(succ_dups)} matching successful debit record(s) confirming a potential duplicate charge review."
                    )
                else:
                    missing.append("Only one confirmed successful transaction was found; confirm the second debit reference.")
            elif domain == "refund":
                pending_refs = [t for t in transactions if "refund" in str(t.get("transaction_type") or "").lower() and str(t.get("status") or "").lower() == "pending"]
                done_refs = [t for t in transactions if "refund" in str(t.get("transaction_type") or "").lower() and str(t.get("status") or "").lower() in {"successful", "completed"}]
                if pending_refs:
                    facts.append(f"Refund {pending_refs[0]['transaction_id']} is currently PENDING settlement (not yet completed).")
                elif done_refs:
                    facts.append(f"Refund {done_refs[0]['transaction_id']} is recorded as COMPLETED.")
                else:
                    missing.append("No linked refund transaction record is stored yet for this purchase.")
            elif domain == "upi":
                failed = [t for t in transactions if str(t.get("status") or "").lower() == "failed"]
                if failed:
                    has_rev = any(t.get("related_reference") == failed[0].get("reference_id") for t in transactions if failed[0].get("reference_id"))
                    if not has_rev:
                        missing.append("No bank-statement debit alert or reversal entry is linked to confirm whether funds actually left the account.")
        else:
            missing.append("No relevant transaction records matched this complaint in PostgreSQL; ask the customer for the transaction ID or UTR.")
    elif domain == "loan_emi":
        if loans:
            ln = loans[0]
            facts.append(
                f"Loan {ln['loan_id']} ({ln.get('loan_type')}, status={ln.get('status')}, "
                f"EMI=INR {float(ln.get('emi_amount') or 0):,.2f}, outstanding=INR {float(ln.get('outstanding_amount') or 0):,.2f}, "
                f"next_due={ln.get('next_due_date')})."
            )
        else:
            missing.append("No linked loan record was found for this customer account.")
        if repayments:
            paid_cnt = sum(1 for r in repayments if str(r.get("status") or "").lower() == "paid")
            facts.append(f"Repayment schedule shows {len(repayments)} installment(s) ({paid_cnt} paid).")
        if transactions:
            facts.append(f"Matched {len(transactions)} loan/EMI transaction record(s) in ledger.")
        else:
            missing.append("No matching EMI debit transaction was found in the ledger.")
    elif domain == "security_fraud":
        if transactions:
            for tx in transactions[:3]:
                cur = tx.get("currency") or "INR"
                amt = float(tx.get("amount") or 0)
                facts.append(
                    f"Flagged transaction {tx['transaction_id']} ({tx.get('transaction_type')}, {cur} {amt:,.2f}, "
                    f"status={tx.get('status')}, ref={tx.get('reference_id') or '—'}, beneficiary={tx.get('merchant_or_beneficiary') or '—'})."
                )
        else:
            missing.append("No matching flagged transaction ID was found; request exact date, amount, and reference.")
        facts.append("AI cannot confirm or dismiss fraud automatically — mandatory human security review applies.")
        missing.append("Customer device/login alert details and channel-freeze confirmation pending investigation.")
    elif domain == "account_auth":
        if customer:
            facts.append(f"Account status is '{customer['status']}' (no transaction records inspected for login/access issues).")
        missing.append("Confirm exact login error message, browser/device, or timestamp if access remains blocked.")
    elif domain == "technical":
        missing.append("No diagnostic logs or screenshots are attached; request steps to reproduce if unresolved.")
    elif domain == "delivery":
        missing.append("No external order/shipment tracking record is linked in the support system.")

    if policies:
        titles = list(dict.fromkeys(p.get("title", "Policy") for p in policies if p.get("title")))
        if titles:
            facts.append(f"Retrieved relevant policy guidance: {', '.join(titles)}.")
    else:
        missing.append("No applicable company policy was found in the Knowledge Base for this topic.")

    return facts, claims, missing


def create_ai_recommendation(
    db: Session,
    *,
    case: SupportCase,
    refund_request_id: str | None = None,
    recommended_action: str,
    requires_approval: bool,
    confidence: float | None,
    reasoning: str,
    verified_facts: list[str],
    customer_claims: list[str],
    missing_information: list[str],
    policy_sources: list[dict],
    suggested_reply: str | None,
    model_used: str | None,
    complaint_summary: str | None = None,
    predicted_category: str | None = None,
    priority_classification: str | None = None,
    root_cause_analysis: str | None = None,
    risk_indicators: list[str] | None = None,
    uncertainty_note: str | None = None,
    data_source: str = "real",
) -> AiRecommendation:
    rec = AiRecommendation(
        recommendation_id=f"REC-{uuid4().hex[:10].upper()}",
        case_id=case.case_id,
        refund_request_id=refund_request_id,
        recommendation_type=map_action_to_recommendation_type(
            recommended_action, requires_approval
        ),
        recommended_action=recommended_action,
        complaint_summary=complaint_summary or case.title,
        predicted_category=predicted_category or case.issue_category,
        priority_classification=priority_classification or case.priority,
        root_cause_analysis=root_cause_analysis or reasoning,
        risk_indicators_json=json.dumps(risk_indicators or []),
        uncertainty_note=uncertainty_note,
        data_source=data_source,
        confidence=confidence,
        reasoning=reasoning,
        verified_facts_json=json.dumps(verified_facts),
        customer_claims_json=json.dumps(customer_claims),
        missing_information_json=json.dumps(missing_information),
        policy_sources_json=json.dumps(policy_sources),
        suggested_reply=suggested_reply,
        model_used=model_used,
        status="pending_review",
    )
    db.add(rec)
    db.flush()
    return rec


def rec_to_response(db: Session, rec: AiRecommendation) -> AiRecommendationResponse:
    case = db.scalar(select(SupportCase).where(SupportCase.case_id == rec.case_id))
    return AiRecommendationResponse(
        recommendation_id=rec.recommendation_id,
        case_id=rec.case_id,
        case_title=case.title if case else None,
        customer_id=case.customer_id if case else None,
        refund_request_id=rec.refund_request_id,
        recommendation_type=rec.recommendation_type,
        recommended_action=rec.recommended_action,
        complaint_summary=rec.complaint_summary or (case.title if case else None),
        predicted_category=rec.predicted_category or (case.issue_category if case else None),
        priority_classification=rec.priority_classification or (case.priority if case else None),
        root_cause_analysis=rec.root_cause_analysis,
        risk_indicators=_loads_list(rec.risk_indicators_json),
        uncertainty_note=rec.uncertainty_note,
        data_source=rec.data_source or "real",
        confidence=rec.confidence,
        reasoning=rec.reasoning,
        verified_facts=_loads_list(rec.verified_facts_json),
        customer_claims=_loads_list(rec.customer_claims_json),
        missing_information=_loads_list(rec.missing_information_json),
        policy_sources=_loads_list(rec.policy_sources_json),
        suggested_reply=rec.suggested_reply,
        model_used=rec.model_used,
        status=rec.status,
        reviewed_by=rec.reviewed_by,
        review_notes=rec.review_notes,
        created_at=rec.created_at.isoformat() if rec.created_at else None,
        reviewed_at=rec.reviewed_at.isoformat() if rec.reviewed_at else None,
    )


def list_recommendations(
    db: Session,
    *,
    status_filter: str | None = None,
    case_id: str | None = None,
    data_source: str | None = None,
) -> list[AiRecommendationResponse]:
    stmt = select(AiRecommendation)
    if status_filter:
        stmt = stmt.where(AiRecommendation.status == status_filter)
    if case_id:
        stmt = stmt.where(AiRecommendation.case_id == case_id)
    if data_source:
        stmt = stmt.where(AiRecommendation.data_source == data_source)
    stmt = stmt.order_by(AiRecommendation.created_at.desc(), AiRecommendation.id.desc())
    return [rec_to_response(db, r) for r in db.scalars(stmt).all()]


def review_recommendation(
    db: Session,
    *,
    recommendation_id: str,
    status: str,
    notes: str,
    admin_user: User,
) -> AiRecommendationResponse:
    rec = db.scalar(
        select(AiRecommendation).where(
            AiRecommendation.recommendation_id == recommendation_id
        )
    )
    if rec is None:
        raise NotFoundError(f"Recommendation '{recommendation_id}' not found.")
    rec.status = status
    rec.reviewed_by = admin_user.email
    rec.review_notes = notes.strip() or None
    rec.reviewed_at = datetime.now(timezone.utc)
    case = db.scalar(select(SupportCase).where(SupportCase.case_id == rec.case_id))
    if case is not None:
        case.admin_decision = status
        case.updated_at = datetime.now(timezone.utc)
    add_audit_event(
        db,
        case_id=rec.case_id,
        actor=admin_user.email,
        actor_role=admin_user.role,
        event_type="ai_recommendation_reviewed",
        details={"recommendation_id": rec.recommendation_id, "status": status},
    )
    db.commit()
    return rec_to_response(db, rec)
