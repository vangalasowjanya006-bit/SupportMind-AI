from typing import Any, Literal

from pydantic import BaseModel, Field

IssueCategory = Literal[
    "Billing Issue",
    "Refund Request",
    "Technical Issue",
    "Technical Problem",
    "Account Issue",
    "Account Access",
    "Subscription Issue",
    "General Inquiry",
    "Other",
    "Unknown",
]

IntentType = Literal[
    "billing_issue",
    "refund_request",
    "technical_issue",
    "account_issue",
    "general_inquiry",
    "unknown",
]

ActionType = Literal[
    "refund",
    "explain_billing",
    "troubleshoot",
    "account_guidance",
    "request_more_information",
    "escalate",
    "no_action",
]

CaseStatus = Literal[
    "open",
    "in_progress",
    "waiting_for_customer",
    "awaiting_approval",
    "resolved",
    "closed",
    "escalated",
    "approval_rejected",
]


class IntentResult(BaseModel):
    intent: IntentType
    issue_category: str
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str = Field(default="")
    extracted_amount: float | None = Field(default=None)
    extracted_reference: str | None = Field(default=None)
    needs_clarification: bool = Field(default=False)
    clarification_question: str | None = Field(default=None)


class ResolutionDecision(BaseModel):
    action: ActionType
    reason: str
    refund_amount: float | None = Field(default=None, ge=0.0)
    target_transaction_ids: list[str] = Field(default_factory=list)
    requires_approval: bool = False
    customer_response_draft: str = ""
    suggested_actions: list[str] = Field(default_factory=list)
    missing_policy_info: bool = False


class SubmitComplaintRequest(BaseModel):
    customer_id: str | None = Field(default=None, max_length=50)
    conversation_id: str | None = Field(default=None, max_length=50)
    title: str | None = Field(default=None, max_length=255)
    message: str = Field(min_length=1, max_length=4000)


class AssistantChatRequest(BaseModel):
    conversation_id: str | None = Field(default=None, max_length=50)
    message: str = Field(min_length=1, max_length=4000)


class CreateCaseRequest(BaseModel):
    customer_id: str | None = Field(default=None, max_length=50)
    transaction_id: str | None = Field(default=None, max_length=50)
    title: str = Field(min_length=3, max_length=255)
    category: str = Field(default="General Support", min_length=2, max_length=100)
    issue_type: str | None = Field(default=None, max_length=100)
    message: str = Field(min_length=5, max_length=4000)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"


class ConvertConversationToCaseRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    category: str = Field(default="Other", min_length=2, max_length=80)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    description: str | None = Field(default=None, max_length=4000)


class UpdateCaseStatusRequest(BaseModel):
    status: CaseStatus | None = None
    priority: Literal["low", "normal", "high", "urgent"] | None = None
    note: str | None = Field(default=None, max_length=1000)
    resolution_note: str | None = Field(default=None, max_length=2000)
    assigned_to_user_id: str | None = Field(default=None, max_length=50)


class SendMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class CaseMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    new_status: CaseStatus | None = None


class PolicySourceRef(BaseModel):
    document_id: str = ""
    chunk_id: str | None = None
    title: str = "Company Policy"
    category: str | None = None
    section: str | None = None
    snippet: str = ""
    score: float = 0.0


class WorkflowEventResponse(BaseModel):
    stage: str
    status: str
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: str | None = None


class AuditEventResponse(BaseModel):
    actor: str = "system"
    actor_role: str = "system"
    event_type: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: str | None = None


class MessageResponse(BaseModel):
    message_id: str
    conversation_id: str
    case_id: str | None = None
    sender_role: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str | None = None


class ConversationSummaryResponse(BaseModel):
    conversation_id: str
    customer_id: str
    title: str
    status: str
    message_count: int = 0
    latest_message: str | None = None
    linked_case_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class ConversationDetailResponse(BaseModel):
    conversation_id: str
    customer_id: str
    title: str
    status: str
    context: dict[str, Any] = Field(default_factory=dict)
    messages: list[MessageResponse] = Field(default_factory=list)
    linked_case_ids: list[str] = Field(default_factory=list)
    created_at: str | None = None
    updated_at: str | None = None


class CaseListItemResponse(BaseModel):
    case_id: str
    customer_id: str
    customer_name: str | None = None
    conversation_id: str | None = None
    title: str
    message: str
    status: str
    priority: str
    issue_category: str
    issue_type: str | None = None
    data_source: str = "real"
    intent: str | None = None
    action: str | None = None
    refund_amount: float | None = None
    requires_approval: bool = False
    assigned_to_user_id: str | None = None
    assigned_agent_name: str | None = None
    transaction_id: str | None = None
    admin_decision: str | None = None
    resolution_note: str | None = None
    resolved_at: str | None = None
    latest_update: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class ApprovalSummaryInCase(BaseModel):
    approval_id: str
    status: str
    action_type: str
    proposed_amount: float | None = None
    reviewer: str | None = None
    reviewer_comments: str | None = None
    created_at: str | None = None
    decided_at: str | None = None


class ActionExecutionSummary(BaseModel):
    action_id: str
    action_type: str
    amount: float | None = None
    execution_mode: str
    status: str
    verified: bool
    executed_by: str
    result: dict[str, Any] = Field(default_factory=dict)
    created_at: str | None = None


class CaseDetailResponse(BaseModel):
    case_id: str
    customer_id: str
    customer: dict[str, Any] | None = None
    conversation_id: str | None = None
    title: str
    message: str
    status: str
    priority: str
    issue_category: str
    issue_type: str | None = None
    data_source: str = "real"
    intent: str | None = None
    intent_confidence: float | None = None
    action: str | None = None
    refund_amount: float | None = None
    reason: str | None = None
    investigation_summary: str | None = None
    requires_approval: bool = False
    assigned_to_user_id: str | None = None
    assigned_agent_name: str | None = None
    transaction_id: str | None = None
    admin_decision: str | None = None
    resolution_note: str | None = None
    resolved_at: str | None = None
    final_response: str | None = None
    policy_sources: list[PolicySourceRef] = Field(default_factory=list)
    evidence: dict[str, Any] = Field(default_factory=dict)
    domain: str | None = None
    transactions: list[dict[str, Any]] = Field(default_factory=list)
    loans: list[dict[str, Any]] = Field(default_factory=list)
    repayments: list[dict[str, Any]] = Field(default_factory=list)
    messages: list[MessageResponse] = Field(default_factory=list)
    approvals: list[ApprovalSummaryInCase] = Field(default_factory=list)
    executions: list[ActionExecutionSummary] = Field(default_factory=list)
    workflow_events: list[WorkflowEventResponse] = Field(default_factory=list)
    audit_events: list[AuditEventResponse] = Field(default_factory=list)
    simulated_mode: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class SupportSubmitResponse(BaseModel):
    case_id: str | None = None
    conversation_id: str
    customer_id: str
    status: str
    issue_category: str
    issue_type: str | None = None
    data_source: str = "real"
    intent: str | None = None
    intent_confidence: float | None = None
    action: str | None = None
    refund_amount: float | None = None
    requires_approval: bool = False
    assistant_message: str
    suggested_actions: list[str] = Field(default_factory=list)
    policy_sources: list[PolicySourceRef] = Field(default_factory=list)
    investigation_summary: str | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)
    workflow_events: list[WorkflowEventResponse] = Field(default_factory=list)
    simulated_mode: bool = True
    provider_status: str = "ok"


class AssistantChatResponse(BaseModel):
    conversation_id: str
    customer_id: str
    issue_category: str
    intent: str | None = None
    suggested_action: str | None = None
    requires_approval: bool = False
    assistant_message: str
    suggested_actions: list[str] = Field(default_factory=list)
    policy_sources: list[PolicySourceRef] = Field(default_factory=list)
    investigation_summary: str | None = None
    provider_status: str = "ok"
    linked_case_id: str | None = None
    simulated_mode: bool = True


class AiSuggestionResponse(BaseModel):
    recommendation_id: str | None = None
    case_id: str
    issue_category: str
    recommendation_type: str | None = None
    recommended_action: str
    reasoning: str
    verified_facts: list[str] = Field(default_factory=list)
    customer_claims: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    requires_approval: bool
    suggested_reply: str
    policy_sources: list[PolicySourceRef] = Field(default_factory=list)
    investigation_summary: str | None = None
    provider_status: str = "ok"


class AgentUserResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
