from datetime import datetime, timedelta, timezone

from app.schemas.support import ResolutionDecision
from app.services.rules_service import analyze_transactions, validate_resolution

NOW = datetime.now(timezone.utc)
POLICIES = [{"document_id": "DOC-1", "title": "Refund Policy", "content": "Duplicate refund policy"}]


def test_detects_duplicate_completed_within_window():
    txs = [
        {"transaction_id": "T1", "amount": 49.99, "currency": "USD", "transaction_type": "subscription", "status": "completed", "created_at": (NOW - timedelta(hours=4)).isoformat()},
        {"transaction_id": "T2", "amount": 49.99, "currency": "USD", "transaction_type": "subscription", "status": "completed", "created_at": (NOW - timedelta(hours=2)).isoformat()},
    ]
    analysis = analyze_transactions(txs)
    assert analysis["has_duplicate_charges"] is True
    assert analysis["recommended_duplicate_refund_amount"] == 49.99


def test_does_not_treat_distant_monthly_charges_as_duplicates():
    txs = [
        {"transaction_id": "T1", "amount": 49.99, "currency": "USD", "transaction_type": "subscription", "status": "completed", "created_at": (NOW - timedelta(days=32)).isoformat()},
        {"transaction_id": "T2", "amount": 49.99, "currency": "USD", "transaction_type": "subscription", "status": "completed", "created_at": (NOW - timedelta(hours=2)).isoformat()},
    ]
    analysis = analyze_transactions(txs)
    assert analysis["has_duplicate_charges"] is False
    assert len(analysis["separated_same_amount_groups"]) == 1


def test_pending_and_completed_are_not_duplicates():
    txs = [
        {"transaction_id": "T1", "amount": 29.0, "currency": "USD", "transaction_type": "subscription", "status": "completed", "created_at": NOW.isoformat()},
        {"transaction_id": "T2", "amount": 29.0, "currency": "USD", "transaction_type": "subscription", "status": "pending", "created_at": NOW.isoformat()},
    ]
    analysis = analyze_transactions(txs)
    assert analysis["has_duplicate_charges"] is False
    assert analysis["pending_count"] == 1


def test_refund_over_threshold_forces_human_approval():
    txs = [
        {"transaction_id": "T1", "amount": 150.0, "currency": "USD", "transaction_type": "subscription", "status": "completed", "created_at": (NOW - timedelta(hours=2)).isoformat()},
        {"transaction_id": "T2", "amount": 150.0, "currency": "USD", "transaction_type": "subscription", "status": "completed", "created_at": (NOW - timedelta(hours=1)).isoformat()},
    ]
    proposal = ResolutionDecision(action="refund", reason="Duplicate found", refund_amount=150.0, requires_approval=False)
    validated = validate_resolution(proposal, customer={"status": "active"}, transactions=txs, policies=POLICIES)
    assert validated.action == "refund"
    assert validated.requires_approval is True
    assert validated.refund_amount == 150.0


def test_missing_policy_forces_escalation():
    proposal = ResolutionDecision(action="refund", reason="Looks refundable", refund_amount=20.0, requires_approval=False, missing_policy_info=True)
    validated = validate_resolution(proposal, customer={"status": "active"}, transactions=[], policies=[])
    assert validated.action == "escalate"
    assert validated.requires_approval is True
    assert validated.missing_policy_info is True


def test_refund_rejected_when_no_transactions():
    proposal = ResolutionDecision(action="refund", reason="Proposed refund", refund_amount=49.99)
    validated = validate_resolution(proposal, customer={"status": "active"}, transactions=[], policies=POLICIES)
    assert validated.action == "request_more_information"
    assert validated.requires_approval is False
