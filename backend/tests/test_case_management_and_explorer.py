def test_full_customer_to_admin_case_lifecycle(client, admin_headers):
    # 1. Register new customer account
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "newuser@example.com",
            "full_name": "New Customer",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    cust_hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    cust_id = reg.json()["user"]["customer_id"]

    # 2. Confirm zero cases initially (no fake data created on signup)
    initial_cases = client.get("/api/cases", headers=cust_hdr)
    assert initial_cases.status_code == 200
    assert initial_cases.json() == []

    # 3. Duplicate email registration blocked
    dup = client.post(
        "/api/auth/register",
        json={
            "email": "newuser@example.com",
            "full_name": "Duplicate",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409

    # 4. Create real support case
    created = client.post(
        "/api/cases",
        json={
            "title": "Invoice PDF missing",
            "category": "Billing Issue",
            "priority": "high",
            "message": "I cannot download my latest invoice PDF from the portal.",
        },
        headers=cust_hdr,
    )
    assert created.status_code == 201
    case_id = created.json()["case_id"]
    assert created.json()["status"] == "open"
    assert created.json()["customer_id"] == cust_id

    # 5. Customer sees own case
    assert len(client.get("/api/cases", headers=cust_hdr).json()) == 1

    # 6. Admin sees same case & assigns real admin agent
    admin_cases = client.get("/api/cases?priority=high", headers=admin_headers)
    assert admin_cases.status_code == 200
    assert any(c["case_id"] == case_id for c in admin_cases.json())

    agents = client.get("/api/admin/agents", headers=admin_headers).json()
    assert len(agents) >= 1

    # 7. Admin replies & sets Waiting for Customer
    replied = client.post(
        f"/api/cases/{case_id}/messages",
        json={"message": "Could you confirm the invoice month?", "new_status": "waiting_for_customer"},
        headers=admin_headers,
    )
    assert replied.status_code == 200
    assert replied.json()["status"] == "waiting_for_customer"

    # 8. Customer sees admin reply & replies back -> reopens to 'open'
    cust_view = client.get(f"/api/cases/{case_id}", headers=cust_hdr).json()
    assert any(m["sender_role"] == "admin" for m in cust_view["messages"])
    cust_reply = client.post(
        f"/api/cases/{case_id}/messages",
        json={"message": "It is the December invoice."},
        headers=cust_hdr,
    )
    assert cust_reply.status_code == 200
    assert cust_reply.json()["status"] == "open"

    # 9. Admin assigns & resolves with resolution note
    resolved = client.patch(
        f"/api/cases/{case_id}/status",
        json={
            "status": "resolved",
            "assigned_to_user_id": agents[0]["user_id"],
            "resolution_note": "Regenerated and attached the December PDF invoice.",
        },
        headers=admin_headers,
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_at"] is not None
    assert resolved.json()["assigned_agent_name"] == agents[0]["full_name"]
    assert "December PDF" in resolved.json()["resolution_note"]


def test_assistant_chat_and_convert_to_case(client, alice_headers, bob_headers):
    # Assistant chat does NOT auto-create a formal support case
    before_count = len(client.get("/api/cases", headers=alice_headers).json())
    chat = client.post(
        "/api/assistant/chat",
        json={"message": "What is your refund policy?"},
        headers=alice_headers,
    )
    assert chat.status_code == 200
    conv_id = chat.json()["conversation_id"]
    assert chat.json()["linked_case_id"] is None
    assert len(client.get("/api/cases", headers=alice_headers).json()) == before_count

    # Bob cannot access Alice's conversation (strict isolation)
    assert client.get(f"/api/conversations/{conv_id}", headers=bob_headers).status_code == 403

    # Alice converts conversation into formal support case
    converted = client.post(
        f"/api/conversations/{conv_id}/create-case",
        json={
            "title": "Follow-up on refund eligibility",
            "category": "Refund Request",
            "priority": "normal",
        },
        headers=alice_headers,
    )
    assert converted.status_code == 201
    case_id = converted.json()["case_id"]
    assert converted.json()["status"] == "open"
    assert len(converted.json()["messages"]) >= 2

    # Bob cannot access Alice's case
    assert client.get(f"/api/cases/{case_id}", headers=bob_headers).status_code == 403


def test_explorer_and_reports_require_admin_and_hide_secrets(client, alice_headers, admin_headers):
    # Customer blocked from explorer & reports
    assert client.get("/api/explorer/tables", headers=alice_headers).status_code == 403
    assert client.get("/api/reports/overview", headers=alice_headers).status_code == 403

    tables = client.get("/api/explorer/tables", headers=admin_headers)
    assert tables.status_code == 200
    names = {t["table_name"] for t in tables.json()}
    assert {"customers", "users", "support_cases", "knowledge_documents", "document_chunks"} <= names

    # Password hashes strictly excluded from users explorer
    users_page = client.get("/api/explorer/tables/users", headers=admin_headers).json()
    assert "password_hash" not in users_page["columns"]
    assert all("password_hash" not in row for row in users_page["rows"])

    # Raw embedding vectors excluded from document_chunks explorer
    chunks_page = client.get("/api/explorer/tables/document_chunks", headers=admin_headers).json()
    assert "embedding" not in chunks_page["columns"]
    assert "embedding_dims" in chunks_page["columns"]

    # Reports return real structured payload
    rep = client.get("/api/reports/overview?range=30d", headers=admin_headers)
    assert rep.status_code == 200
    assert rep.json()["period_label"] == "Last 30 Days"
    assert rep.json()["avg_resolution_hours"] is None  # no resolved cases yet in fresh fixture
