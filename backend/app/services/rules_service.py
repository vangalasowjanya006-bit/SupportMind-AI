"""Deterministic business rules for duplicate billing, refund eligibility, and approvals."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.config import get_settings
from app.schemas.support import ResolutionDecision


def _parse_dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def analyze_transactions(
    transactions: list[dict[str, Any]],
    *,
    duplicate_window_hours: int | None = None,
    refund_eligibility_days: int | None = None,
) -> dict[str, Any]:
    """Deterministically analyze customer transactions for duplicates, holds, and eligibility."""
    settings = get_settings()
    window_hours = (
        duplicate_window_hours
        if duplicate_window_hours is not None
        else settings.duplicate_window_hours
    )
    eligibility_days = (
        refund_eligibility_days
        if refund_eligibility_days is not None
        else settings.refund_eligibility_days
    )
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=eligibility_days)

    completed_by_key: dict[tuple[float, str, str], list[dict[str, Any]]] = defaultdict(list)
    pending_txs: list[dict[str, Any]] = []
    failed_txs: list[dict[str, Any]] = []
    refunded_txs: list[dict[str, Any]] = []
    separated_same_amount: list[dict[str, Any]] = []

    for tx in transactions:
        status = str(tx.get("status", "")).lower().strip()
        if status == "pending":
            pending_txs.append(tx)
            continue
        if status == "failed":
            failed_txs.append(tx)
            continue
        if status in {"refunded", "reversed"}:
            refunded_txs.append(tx)
            continue
        if status != "completed":
            continue

        try:
            amount = round(float(tx["amount"]), 2)
        except (KeyError, TypeError, ValueError):
            continue
        currency = str(tx.get("currency", "USD")).upper().strip()
        tx_type = str(tx.get("transaction_type") or tx.get("type") or "").lower().strip()
        if not tx_type:
            continue
        completed_by_key[(amount, currency, tx_type)].append(tx)

    duplicate_groups: list[dict[str, Any]] = []
    duplicate_refund_total = 0.0

    for (amount, currency, tx_type), group in completed_by_key.items():
        if len(group) < 2:
            continue

        # Sort chronologically; transactions without timestamps are compared cautiously
        dated = sorted(
            group,
            key=lambda t: _parse_dt(t.get("created_at")) or datetime.min.replace(tzinfo=timezone.utc),
        )
        cluster: list[dict[str, Any]] = [dated[0]]
        clusters: list[list[dict[str, Any]]] = []

        for tx in dated[1:]:
            prev_dt = _parse_dt(cluster[-1].get("created_at"))
            curr_dt = _parse_dt(tx.get("created_at"))
            if prev_dt is None or curr_dt is None:
                # If timestamps are missing, group cautiously as candidate duplicate
                cluster.append(tx)
            elif abs((curr_dt - prev_dt).total_seconds()) <= window_hours * 3600:
                cluster.append(tx)
            else:
                clusters.append(cluster)
                cluster = [tx]
        clusters.append(cluster)

        found_dup_cluster = False
        for c in clusters:
            if len(c) >= 2:
                found_dup_cluster = True
                extra_count = len(c) - 1
                refundable_amt = round(amount * extra_count, 2)
                latest_dt = _parse_dt(c[-1].get("created_at"))
                within_window = latest_dt is None or latest_dt >= cutoff
                duplicate_groups.append(
                    {
                        "amount": amount,
                        "currency": currency,
                        "transaction_type": tx_type,
                        "transaction_ids": [t.get("transaction_id") or t.get("id") for t in c],
                        "duplicate_count": extra_count,
                        "refundable_amount": refundable_amt,
                        "within_refund_window": within_window,
                    }
                )
                duplicate_refund_total += refundable_amt
        if not found_dup_cluster:
            separated_same_amount.append(
                {
                    "amount": amount,
                    "currency": currency,
                    "transaction_type": tx_type,
                    "transaction_ids": [t.get("transaction_id") or t.get("id") for t in group],
                    "note": f"Same amount charges are more than {window_hours}h apart (likely separate billing cycles).",
                }
            )

    eligible_completed = [
        tx
        for group in completed_by_key.values()
        for tx in group
        if (_parse_dt(tx.get("created_at")) is None or _parse_dt(tx.get("created_at")) >= cutoff)
    ]

    return {
        "total_transactions": len(transactions),
        "completed_count": sum(len(g) for g in completed_by_key.values()),
        "pending_count": len(pending_txs),
        "failed_count": len(failed_txs),
        "refunded_count": len(refunded_txs),
        "has_duplicate_charges": len(duplicate_groups) > 0,
        "duplicate_groups": duplicate_groups,
        "recommended_duplicate_refund_amount": round(duplicate_refund_total, 2),
        "separated_same_amount_groups": separated_same_amount,
        "pending_transactions": [
            {
                "transaction_id": t.get("transaction_id") or t.get("id"),
                "amount": float(t.get("amount", 0)),
                "currency": t.get("currency", "USD"),
                "transaction_type": t.get("transaction_type") or t.get("type"),
            }
            for t in pending_txs
        ],
        "failed_transactions": [
            {
                "transaction_id": t.get("transaction_id") or t.get("id"),
                "amount": float(t.get("amount", 0)),
                "currency": t.get("currency", "USD"),
                "transaction_type": t.get("transaction_type") or t.get("type"),
            }
            for t in failed_txs
        ],
        "eligible_completed_count": len(eligible_completed),
        "duplicate_window_hours": window_hours,
        "refund_eligibility_days": eligibility_days,
    }


def validate_resolution(
    decision: ResolutionDecision,
    *,
    customer: dict[str, Any] | None,
    transactions: list[dict[str, Any]],
    policies: list[dict[str, Any]],
    analysis: dict[str, Any] | None = None,
) -> ResolutionDecision:
    """Apply deterministic policy and business rules to an LLM proposal.

    The LLM may NEVER authorize a financial action directly.
    """
    settings = get_settings()
    threshold = float(settings.auto_refund_max_amount)
    tx_analysis = analysis or analyze_transactions(transactions)

    # Rule 1: Missing policy coverage -> never invent rules, always escalate
    if decision.missing_policy_info or (
        not policies and decision.action in {"refund", "escalate"}
    ):
        return ResolutionDecision(
            action="escalate",
            reason=(
                "Applicable company policy guidance is not available in the knowledge base. "
                "Escalating for human review rather than assuming policy terms."
            ),
            refund_amount=decision.refund_amount,
            target_transaction_ids=decision.target_transaction_ids,
            requires_approval=True,
            customer_response_draft=decision.customer_response_draft,
            suggested_actions=decision.suggested_actions or ["Check case status", "Await specialist review"],
            missing_policy_info=True,
        )

    # Non-refund actions preserve safe routing with escalation approval flag
    if decision.action != "refund":
        requires_approval = decision.requires_approval or (decision.action == "escalate")
        return ResolutionDecision(
            action=decision.action,
            reason=decision.reason,
            refund_amount=None,
            target_transaction_ids=decision.target_transaction_ids,
            requires_approval=requires_approval,
            customer_response_draft=decision.customer_response_draft,
            suggested_actions=decision.suggested_actions,
            missing_policy_info=decision.missing_policy_info,
        )

    # Rule 2: Refund requires verified customer transactions
    if not transactions:
        return ResolutionDecision(
            action="request_more_information",
            reason=(
                "A refund was proposed, but no transactions were found on the customer account. "
                "Please ask the customer for payment date, amount, and reference number."
            ),
            refund_amount=None,
            target_transaction_ids=[],
            requires_approval=False,
            suggested_actions=["Provide receipt or transaction reference", "Contact billing specialist"],
        )

    # Rule 3: Verify duplicate charges or explicit eligible completed transaction
    verified_amount: float | None = None
    verified_tx_ids: list[str] = []
    requires_approval = decision.requires_approval

    if tx_analysis["has_duplicate_charges"]:
        verified_amount = float(tx_analysis["recommended_duplicate_refund_amount"])
        verified_tx_ids = [
            tx_id
            for grp in tx_analysis["duplicate_groups"]
            for tx_id in grp["transaction_ids"]
        ]
        # If any duplicate group is outside eligibility window, require manual approval
        if any(not grp["within_refund_window"] for grp in tx_analysis["duplicate_groups"]):
            requires_approval = True
    elif tx_analysis["eligible_completed_count"] > 0 and decision.target_transaction_ids:
        # Non-duplicate refund request referencing specific completed transaction(s)
        tx_map = {
            str(t.get("transaction_id") or t.get("id")): t
            for t in transactions
            if str(t.get("status", "")).lower() == "completed"
        }
        matched = [tx_map[tid] for tid in decision.target_transaction_ids if tid in tx_map]
        if matched:
            verified_tx_ids = [str(t.get("transaction_id") or t.get("id")) for t in matched]
            max_tx_amount = round(sum(float(t["amount"]) for t in matched), 2)
            requested = (
                round(float(decision.refund_amount), 2)
                if decision.refund_amount is not None
                else max_tx_amount
            )
            verified_amount = min(requested, max_tx_amount)
            # Non-duplicate refunds always undergo human approval review
            requires_approval = True
        else:
            return ResolutionDecision(
                action="request_more_information",
                reason=(
                    "A refund was proposed, but no verified completed duplicate or eligible "
                    "transaction ID matched the request."
                ),
                refund_amount=None,
                target_transaction_ids=[],
                requires_approval=False,
                suggested_actions=["Confirm transaction ID", "Request human review"],
            )
    else:
        # Check if user only has pending or failed transactions
        if tx_analysis["pending_count"] > 0 or tx_analysis["failed_count"] > 0:
            return ResolutionDecision(
                action="explain_billing",
                reason=(
                    "No duplicate completed charges were verified. Pending or failed charges "
                    "were found instead, which are not eligible for refund execution."
                ),
                refund_amount=None,
                target_transaction_ids=[],
                requires_approval=False,
                suggested_actions=["Wait 3-5 business days for hold release", "Ask another billing question"],
            )
        if tx_analysis["separated_same_amount_groups"]:
            return ResolutionDecision(
                action="request_more_information",
                reason=(
                    "Same-amount completed charges were found, but they occurred outside the "
                    f"{tx_analysis['duplicate_window_hours']}-hour duplicate window and may represent "
                    "separate billing cycles. Manual confirmation is needed before refunding."
                ),
                refund_amount=None,
                target_transaction_ids=[],
                requires_approval=False,
                suggested_actions=["Confirm which billing cycle is disputed", "Request manual review"],
            )
        return ResolutionDecision(
            action="request_more_information",
            reason=(
                "A refund was proposed, but duplicate completed transactions were not verified "
                "and no eligible transaction was specified."
            ),
            refund_amount=None,
            target_transaction_ids=[],
            requires_approval=False,
            suggested_actions=["Share the charge date and amount", "Request specialist escalation"],
        )

    # Rule 4: Validate amount bounds and approval threshold
    if verified_amount is None or verified_amount <= 0:
        return ResolutionDecision(
            action="request_more_information",
            reason="Verified refund amount must be greater than zero.",
            refund_amount=None,
            target_transaction_ids=verified_tx_ids,
            requires_approval=False,
        )

    if verified_amount > threshold:
        requires_approval = True

    # Rule 5: Non-active account status always requires human review for financial actions
    if customer and str(customer.get("status", "active")).lower() != "active":
        requires_approval = True

    # Ensure reason notes threshold if triggered
    reason = decision.reason
    if requires_approval and verified_amount > threshold and "approval" not in reason.lower():
        reason = (
            f"{reason} Because the verified refund amount (${verified_amount:.2f}) exceeds "
            f"the automatic approval limit (${threshold:.2f}), human manager approval is required."
        )

    return ResolutionDecision(
        action="refund",
        reason=reason,
        refund_amount=round(verified_amount, 2),
        target_transaction_ids=verified_tx_ids,
        requires_approval=requires_approval,
        customer_response_draft=decision.customer_response_draft,
        suggested_actions=decision.suggested_actions,
        missing_policy_info=decision.missing_policy_info,
    )
