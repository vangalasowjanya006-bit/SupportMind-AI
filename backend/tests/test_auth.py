def test_valid_login_and_me(client):
    res = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "CustomerPass123!"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["user"]["role"] == "customer"
    assert data["user"]["customer_id"] == "C1001"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"


def test_invalid_authentication(client):
    bad = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrong-password"},
    )
    assert bad.status_code == 401

    missing = client.get("/api/cases")
    assert missing.status_code == 401


def test_unauthorized_admin_operation(client, alice_headers):
    assert client.get("/api/dashboard/metrics", headers=alice_headers).status_code == 403
    assert client.get("/api/approvals", headers=alice_headers).status_code == 403
    assert client.get("/api/knowledge/documents", headers=alice_headers).status_code == 403
    assert client.get("/api/system/status", headers=alice_headers).status_code == 403


def test_customer_cannot_access_other_customer_records(client, alice_headers):
    assert client.get("/api/customers/C1002", headers=alice_headers).status_code == 403
    assert client.get("/api/customers/C1001", headers=alice_headers).status_code == 200
