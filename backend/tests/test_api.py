def test_health_and_readiness(client):
    assert client.get("/health").status_code == 200
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "available"


def test_duplicate_billing_and_conversation_persistence(client, alice_headers):
    first = client.post(
        "/api/support/complaints",
        json={"message": "I was charged twice for my subscription."},
        headers=alice_headers,
    )
    assert first.status_code == 201
    payload = first.json()
    assert payload["action"] == "refund"
    assert payload["refund_amount"] == 49.99
    assert payload["status"] == "resolved"
    conv_id = payload["conversation_id"]
    case_id = payload["case_id"]

    # Follow-up message retains conversation context
    followup = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"message": "Yes, the monthly subscription."},
        headers=alice_headers,
    )
    assert followup.status_code == 200
    conv = client.get(f"/api/conversations/{conv_id}", headers=alice_headers)
    assert conv.status_code == 200
    assert len(conv.json()["messages"]) == 4

    case_detail = client.get(f"/api/cases/{case_id}", headers=alice_headers)
    assert case_detail.status_code == 200
    assert len(case_detail.json()["executions"]) >= 1
    assert case_detail.json()["executions"][0]["execution_mode"] == "simulated"


def test_no_matching_transactions_case(client, eve_headers):
    res = client.post(
        "/api/support/complaints",
        json={"message": "Please refund my payment from yesterday."},
        headers=eve_headers,
    )
    assert res.status_code == 201
    assert res.json()["action"] == "request_more_information"
    assert res.json()["requires_approval"] is False


def test_refund_requiring_approval_and_approve_flow(client, bob_headers, admin_headers):
    res = client.post(
        "/api/support/complaints",
        json={"message": "I was charged twice for my Enterprise subscription."},
        headers=bob_headers,
    )
    assert res.status_code == 201
    assert res.json()["status"] == "awaiting_approval"
    assert res.json()["refund_amount"] == 150.0
    case_id = res.json()["case_id"]

    approvals = client.get("/api/approvals?status=pending", headers=admin_headers)
    assert approvals.status_code == 200
    target = next(a for a in approvals.json() if a["case_id"] == case_id)

    approved = client.post(
        f"/api/approvals/{target['approval_id']}/approve",
        json={"comments": "Verified duplicate charges T2001 and T2002."},
        headers=admin_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    case_after = client.get(f"/api/cases/{case_id}", headers=admin_headers)
    assert case_after.json()["status"] == "resolved"
    assert len(case_after.json()["executions"]) == 1


def test_refund_requiring_approval_and_reject_flow(client, bob_headers, admin_headers):
    res = client.post(
        "/api/support/complaints",
        json={"message": "I want a duplicate refund for my $150 charge."},
        headers=bob_headers,
    )
    assert res.status_code == 201
    case_id = res.json()["case_id"]
    approvals = client.get("/api/approvals?status=pending", headers=admin_headers).json()
    target = next(a for a in approvals if a["case_id"] == case_id)

    rejected = client.post(
        f"/api/approvals/{target['approval_id']}/reject",
        json={"comments": "Need bank statement verification first."},
        headers=admin_headers,
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    case_after = client.get(f"/api/cases/{case_id}", headers=admin_headers)
    assert case_after.json()["status"] == "approval_rejected"


def test_knowledge_upload_reprocess_and_delete(client, admin_headers):
    upload = client.post(
        "/api/knowledge/documents",
        files={"file": ("sla_policy.md", b"# SLA Policy\n\nSupport replies within 4 hours.", "text/markdown")},
        data={"title": "SLA Policy", "category": "General"},
        headers=admin_headers,
    )
    assert upload.status_code == 201
    doc_id = upload.json()["document_id"]
    assert upload.json()["status"] == "indexed"
    assert upload.json()["chunk_count"] >= 1

    reproc = client.post(f"/api/knowledge/documents/{doc_id}/reprocess", headers=admin_headers)
    assert reproc.status_code == 200
    assert reproc.json()["status"] == "indexed"

    search = client.post(
        "/api/knowledge/search",
        json={"query": "SLA response 4 hours"},
        headers=admin_headers,
    )
    assert search.status_code == 200
    assert any(hit["document_id"] == doc_id for hit in search.json())

    deleted = client.delete(f"/api/knowledge/documents/{doc_id}", headers=admin_headers)
    assert deleted.status_code == 204


def test_dashboard_metrics_and_system_status(client, admin_headers):
    metrics = client.get("/api/dashboard/metrics", headers=admin_headers)
    assert metrics.status_code == 200
    assert metrics.json()["total_customers"] == 4
    assert metrics.json()["indexed_documents"] == 2

    sys_status = client.get("/api/system/status", headers=admin_headers)
    assert sys_status.status_code == 200
    assert sys_status.json()["llm_provider"] in {"gemini", "groq"}
    assert sys_status.json()["simulated_execution_mode"] is True
