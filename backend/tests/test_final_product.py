"""Tests for the final product completion pass (Phase 1-13)."""

import hashlib
import hmac
import json

from app.core.config import get_settings


def test_profile_view_and_update(client, alice_headers):
    me = client.get("/api/auth/me", headers=alice_headers)
    assert me.status_code == 200
    assert me.json()["plan"] == "Pro Monthly"
    assert me.json()["account_status"] == "active"

    upd = client.patch(
        "/api/auth/me",
        headers=alice_headers,
        json={"full_name": "Alice Updated", "plan": "Enterprise"},
    )
    assert upd.status_code == 200
    data = upd.json()
    assert data["full_name"] == "Alice Updated"
    assert data["plan"] == "Enterprise"

    me2 = client.get("/api/auth/me", headers=alice_headers)
    assert me2.json()["full_name"] == "Alice Updated"
    assert me2.json()["plan"] == "Enterprise"


def test_transactions_isolation_and_filters(client, alice_headers, bob_headers, admin_headers):
    alice_txs = client.get("/api/transactions", headers=alice_headers)
    assert alice_txs.status_code == 200
    assert {t["transaction_id"] for t in alice_txs.json()} == {"T1001", "T1002"}

    # Cross-customer access forbidden
    forbidden = client.get("/api/transactions/T2001", headers=alice_headers)
    assert forbidden.status_code == 403

    # Bob sees only his own
    bob_txs = client.get("/api/transactions", headers=bob_headers)
    assert {t["transaction_id"] for t in bob_txs.json()} == {"T2001", "T2002"}

    # Admin sees all 6 seeded test transactions
    admin_txs = client.get("/api/transactions", headers=admin_headers)
    assert admin_txs.status_code == 200
    assert len(admin_txs.json()) == 6

    # Status filter
    pending_only = client.get("/api/transactions?status=pending", headers=admin_headers)
    assert [t["transaction_id"] for t in pending_only.json()] == ["T3002"]


def test_payment_provider_not_configured_and_webhook_idempotency(client, alice_headers, monkeypatch):
    # Requires authentication
    assert client.get("/api/payments/status").status_code == 401

    # Default: honestly not configured
    st = client.get("/api/payments/status", headers=alice_headers)
    assert st.status_code == 200
    body = st.json()
    assert body["configured"] is False
    assert body["mode"] == "none"
    assert body["simulated_execution_mode"] is True

    # Without webhook secret, webhook endpoint refuses (503/401)
    denied = client.post(
        "/api/payments/webhooks/testpay",
        content=b'{"id":"evt_1","type":"payment.succeeded"}',
        headers={"Content-Type": "application/json"},
    )
    assert denied.status_code in (400, 401, 503)

    # With full sandbox provider credentials + webhook secret configured
    secret = "whsec_unit_test_secret_123"
    monkeypatch.setenv("PAYMENT_PROVIDER", "testpay")
    monkeypatch.setenv("PAYMENT_MODE", "sandbox")
    monkeypatch.setenv("PAYMENT_API_KEY", "sk_test_dummy_for_unit_test")
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", secret)
    get_settings.cache_clear()

    payload = json.dumps({"id": "evt_unique_1", "type": "payment.succeeded"}).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()

    # Bad signature rejected
    bad = client.post(
        "/api/payments/webhooks/testpay",
        content=payload,
        headers={"Content-Type": "application/json", "X-Webhook-Signature": "deadbeef"},
    )
    assert bad.status_code == 401

    # Valid signature accepted once
    ok1 = client.post(
        "/api/payments/webhooks/testpay",
        content=payload,
        headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
    )
    assert ok1.status_code == 200
    assert ok1.json()["duplicate"] is False

    # Replayed identical event detected as duplicate
    ok2 = client.post(
        "/api/payments/webhooks/testpay",
        content=payload,
        headers={"Content-Type": "application/json", "X-Webhook-Signature": sig},
    )
    assert ok2.status_code == 200
    assert ok2.json()["duplicate"] is True

    get_settings.cache_clear()


def test_refund_request_lifecycle_and_notifications(
    client, alice_headers, bob_headers, admin_headers
):
    # Alice creates a case linked to her real transaction T1001
    case_res = client.post(
        "/api/cases",
        headers=alice_headers,
        json={
            "title": "Duplicate charge on T1001",
            "category": "Refund Request",
            "message": "I was charged twice for my Pro Monthly plan.",
            "priority": "high",
            "transaction_id": "T1001",
        },
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["case_id"]
    assert case_res.json()["transaction_id"] == "T1001"

    # Cross-customer transaction link rejected
    bad_tx = client.post(
        "/api/cases",
        headers=alice_headers,
        json={
            "title": "Bad tx link",
            "category": "Billing Issue",
            "message": "Trying someone else's transaction.",
            "priority": "normal",
            "transaction_id": "T2001",
        },
    )
    assert bad_tx.status_code == 422

    # Alice submits refund request
    rf_res = client.post(
        "/api/refund-requests",
        headers=alice_headers,
        json={
            "case_id": case_id,
            "transaction_id": "T1001",
            "amount": 49.99,
            "currency": "USD",
            "reason": "Duplicate subscription charge within 2 hours.",
        },
    )
    assert rf_res.status_code == 201
    rf_id = rf_res.json()["refund_request_id"]
    assert rf_res.json()["execution_mode"] == "simulated"
    assert rf_res.json()["status"] == "pending"

    # Bob cannot see Alice's refund request
    assert client.get("/api/refund-requests", headers=bob_headers).json() == []

    # Customer cannot approve own refund request
    assert (
        client.post(
            f"/api/refund-requests/{rf_id}/decide",
            headers=alice_headers,
            json={"decision": "approve", "notes": "self approve"},
        ).status_code
        == 403
    )

    # Admin requests more info, then approves
    more_info = client.post(
        f"/api/refund-requests/{rf_id}/decide",
        headers=admin_headers,
        json={"decision": "request_more_information", "notes": "Please confirm last 4 digits."},
    )
    assert more_info.status_code == 200
    assert more_info.json()["status"] == "waiting_for_info"

    approve = client.post(
        f"/api/refund-requests/{rf_id}/decide",
        headers=admin_headers,
        json={"decision": "approve", "notes": "Verified duplicate charge T1001/T1002."},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "simulated"

    # Second decision blocked (idempotency / already finalized)
    dup = client.post(
        f"/api/refund-requests/{rf_id}/decide",
        headers=admin_headers,
        json={"decision": "approve", "notes": "Try again"},
    )
    assert dup.status_code in (400, 409)

    # Transaction balance updated
    tx = client.get("/api/transactions/T1001", headers=alice_headers).json()
    assert tx["refunded_amount"] == 49.99

    # Alice received real persisted notifications
    notes = client.get("/api/notifications", headers=alice_headers)
    assert notes.status_code == 200
    note_list = notes.json()
    assert len(note_list) >= 2
    first_id = note_list[0]["notification_id"]
    mark_one = client.patch(f"/api/notifications/{first_id}/read", headers=alice_headers)
    assert mark_one.status_code == 200
    assert mark_one.json()["is_read"] is True

    mark_all = client.post("/api/notifications/read-all", headers=alice_headers)
    assert mark_all.status_code == 200


def test_ai_recommendation_persisted_and_reviewed(client, eve_headers, admin_headers):
    # Eve has zero transactions in DB
    case_res = client.post(
        "/api/cases",
        headers=eve_headers,
        json={
            "title": "I think I was charged twice",
            "category": "Billing Issue",
            "message": "Please check my account for a double charge.",
            "priority": "normal",
        },
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["case_id"]

    # Admin triggers internal AI Agent analysis
    sug = client.post(f"/api/cases/{case_id}/ai-suggest", headers=admin_headers)
    assert sug.status_code == 200
    body = sug.json()
    assert body["recommendation_id"].startswith("REC-")
    assert any("No billing or payment records" in f for f in body["verified_facts"])
    assert len(body["customer_claims"]) >= 1
    assert any("No matching billing/invoice reference" in m for m in body["missing_information"])

    # Also verify a Login Problem NEVER emits transaction/payment warnings
    login_case = client.post(
        "/api/cases",
        headers=eve_headers,
        json={
            "title": "Cannot sign in after changing password",
            "category": "Account & Authentication",
            "issue_type": "Login Problem",
            "message": "I keep getting invalid credentials when trying to log in.",
            "priority": "normal",
        },
    )
    assert login_case.status_code == 201
    login_id = login_case.json()["case_id"]
    login_sug = client.post(f"/api/cases/{login_id}/ai-suggest", headers=admin_headers).json()
    combined = " ".join(login_sug["verified_facts"] + login_sug["missing_information"] + [login_sug.get("investigation_summary") or ""]).lower()
    assert "transaction" not in combined
    assert "payment claim" not in combined

    # Recommendation is persisted & listed
    rec_id = body["recommendation_id"]
    recs = client.get("/api/recommendations?status=pending_review", headers=admin_headers)
    assert recs.status_code == 200
    assert any(r["recommendation_id"] == rec_id for r in recs.json())

    # Admin marks recommendation overridden
    rev = client.post(
        f"/api/recommendations/{rec_id}/review",
        headers=admin_headers,
        json={"status": "overridden", "notes": "Manually asked customer for invoice PDF."},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "overridden"


def test_audit_history_explorer_16_tables_and_reports(client, alice_headers, admin_headers):
    # Customer blocked from admin endpoints
    assert client.get("/api/audit-events", headers=alice_headers).status_code == 403
    assert client.get("/api/recommendations", headers=alice_headers).status_code == 403

    # Audit history pagination works
    aud = client.get("/api/audit-events?page=1&page_size=10", headers=admin_headers)
    assert aud.status_code == 200
    assert "items" in aud.json() and aud.json()["total_pages"] >= 1

    # Explorer exposes all 16 application tables with zero secrets/embeddings
    tbls = client.get("/api/explorer/tables", headers=admin_headers)
    assert tbls.status_code == 200
    names = {t["table_name"] for t in tbls.json()}
    expected = {
        "users",
        "customers",
        "transactions",
        "support_cases",
        "conversations",
        "messages",
        "refund_requests",
        "approvals",
        "ai_recommendations",
        "action_executions",
        "knowledge_documents",
        "document_chunks",
        "workflow_events",
        "audit_events",
        "notifications",
        "payment_webhook_events",
    }
    assert expected.issubset(names)

    users_page = client.get("/api/explorer/tables/users", headers=admin_headers)
    assert users_page.status_code == 200
    assert "password_hash" not in users_page.json()["columns"]

    chunks_page = client.get("/api/explorer/tables/document_chunks", headers=admin_headers)
    assert chunks_page.status_code == 200
    assert "embedding" not in chunks_page.json()["columns"]

    # Dashboard & expanded reports
    dash = client.get("/api/dashboard/metrics", headers=admin_headers)
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_transactions"] == 6
    assert "pending_actions" in d

    rep = client.get("/api/reports/overview?range=all", headers=admin_headers)
    assert rep.status_code == 200
    r = rep.json()
    assert r["real_transaction_count"] == 6
    assert r["sandbox_transaction_count"] == 0
    assert "payment_status_breakdown" in r
    assert "registrations_trend" in r
    assert "recommendation_outcomes" in r
