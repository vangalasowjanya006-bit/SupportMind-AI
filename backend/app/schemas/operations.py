from typing import Any, Literal

from pydantic import BaseModel, Field


class PaymentProviderStatusResponse(BaseModel):
    configured: bool
    provider: str | None = None
    mode: Literal["none", "sandbox", "live"] = "none"
    simulated_execution_mode: bool = True
    webhook_configured: bool = False
    message: str
    required_env_vars: list[str] = Field(default_factory=list)


class CreateRefundRequestPayload(BaseModel):
    case_id: str = Field(min_length=3, max_length=50)
    transaction_id: str | None = Field(default=None, max_length=50)
    amount: float = Field(gt=0.0, le=100000.0)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    reason: str = Field(min_length=5, max_length=2000)


class DecideRefundRequestPayload(BaseModel):
    decision: Literal["approve", "reject", "request_more_information"]
    notes: str = Field(min_length=1, max_length=1500)


class RefundRequestResponse(BaseModel):
    refund_request_id: str
    case_id: str
    customer_id: str
    customer_name: str | None = None
    transaction_id: str | None = None
    amount: float
    currency: str
    reason: str
    eligibility_status: str
    status: str
    execution_mode: str
    requested_by: str
    reviewed_by: str | None = None
    review_notes: str | None = None
    provider_refund_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    decided_at: str | None = None


class AiRecommendationResponse(BaseModel):
    recommendation_id: str
    case_id: str
    case_title: str | None = None
    customer_id: str | None = None
    refund_request_id: str | None = None
    recommendation_type: str
    recommended_action: str
    complaint_summary: str | None = None
    predicted_category: str | None = None
    priority_classification: str | None = None
    root_cause_analysis: str | None = None
    risk_indicators: list[str] = Field(default_factory=list)
    uncertainty_note: str | None = None
    data_source: str = "real"
    confidence: float | None = None
    reasoning: str
    verified_facts: list[str] = Field(default_factory=list)
    customer_claims: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    policy_sources: list[dict[str, Any]] = Field(default_factory=list)
    suggested_reply: str | None = None
    model_used: str | None = None
    status: str
    reviewed_by: str | None = None
    review_notes: str | None = None
    created_at: str | None = None
    reviewed_at: str | None = None


class ReviewRecommendationPayload(BaseModel):
    status: Literal["accepted", "overridden", "rejected"]
    notes: str = Field(default="", max_length=1000)


class NotificationResponse(BaseModel):
    notification_id: str
    case_id: str | None = None
    title: str
    message: str
    notification_type: str
    is_read: bool
    created_at: str | None = None


class AuditHistoryPage(BaseModel):
    items: list[dict[str, Any]]
    total_count: int
    page: int
    page_size: int
    total_pages: int
