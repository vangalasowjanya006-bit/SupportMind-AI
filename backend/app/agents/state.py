from typing import Any, TypedDict


class SupportState(TypedDict, total=False):
    # Input
    customer_id: str
    conversation_id: str | None
    message: str
    conversation_history: list[dict[str, str]]
    previous_context: dict[str, Any]

    # Stage 1: Intent understanding
    intent: str
    issue_category: str
    intent_confidence: float
    intent_summary: str
    extracted_amount: float | None
    extracted_reference: str | None
    needs_clarification: bool
    clarification_question: str | None

    # Stage 2: Customer & transaction investigation
    customer: dict[str, Any] | None
    transactions: list[dict[str, Any]]
    prior_cases: list[dict[str, Any]]
    investigation_findings: dict[str, Any]
    investigation_summary: str

    # Stage 3: Policy retrieval (RAG)
    policies: list[dict[str, Any]]
    missing_policy_info: bool

    # Stage 4: Resolution reasoning
    proposed_action: str
    proposed_reason: str
    proposed_refund_amount: float | None
    proposed_target_tx_ids: list[str]
    proposed_requires_approval: bool
    response_draft: str
    suggested_actions: list[str]

    # Stage 5: Deterministic validation & final response
    action: str
    reason: str
    refund_amount: float | None
    requires_approval: bool
    status: str
    final_response: str
    execute_simulated_action: bool
    simulated_action_details: dict[str, Any] | None

    # Metadata & workflow trace
    workflow_events: list[dict[str, Any]]
    provider_status: str
    error: str | None
