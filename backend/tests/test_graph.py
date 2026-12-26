from app.agents.graph import build_support_graph


def test_graph_duplicate_billing_auto_refund_simulated(db_session):
    graph = build_support_graph(db_session)
    result = graph.invoke(
        {
            "customer_id": "C1001",
            "message": "I was charged twice for my subscription.",
            "conversation_history": [],
            "previous_context": {},
            "workflow_events": [],
        }
    )
    assert result["issue_category"] == "Billing Issue"
    assert result["action"] == "refund"
    assert result["refund_amount"] == 49.99
    assert result["requires_approval"] is False
    assert result["status"] == "resolved"
    assert result["execute_simulated_action"] is True
    assert result["provider_status"] == "provider_unavailable"  # graceful fallback tested!


def test_graph_high_value_duplicate_requires_approval(db_session):
    graph = build_support_graph(db_session)
    result = graph.invoke(
        {
            "customer_id": "C1002",
            "message": "I was charged twice for my Enterprise seat pack.",
            "conversation_history": [],
            "previous_context": {},
            "workflow_events": [],
        }
    )
    assert result["action"] == "refund"
    assert result["refund_amount"] == 150.0
    assert result["requires_approval"] is True
    assert result["status"] == "awaiting_approval"


def test_graph_customer_not_found(db_session):
    graph = build_support_graph(db_session)
    result = graph.invoke(
        {
            "customer_id": "UNKNOWN",
            "message": "I was charged twice.",
            "conversation_history": [],
            "previous_context": {},
            "workflow_events": [],
        }
    )
    assert result["error"] == "Customer not found"
    assert result["customer"] is None


def test_graph_pending_charge_explained_not_refunded(db_session):
    graph = build_support_graph(db_session)
    result = graph.invoke(
        {
            "customer_id": "C1003",
            "message": "I see a pending charge and a completed charge of the same amount.",
            "conversation_history": [],
            "previous_context": {},
            "workflow_events": [],
        }
    )
    assert result["action"] == "explain_billing"
    assert result["status"] == "resolved"
    assert result["execute_simulated_action"] is False


def test_graph_missing_policy_escalates(db_session):
    graph = build_support_graph(db_session)
    result = graph.invoke(
        {
            "customer_id": "C1001",
            "message": "Can you cover my intergalactic yacht insurance claim?",
            "conversation_history": [],
            "previous_context": {},
            "workflow_events": [],
        }
    )
    assert result["missing_policy_info"] is True
    assert result["action"] == "escalate"
    assert result["requires_approval"] is True
    assert result["status"] == "awaiting_approval"
