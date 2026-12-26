from typing import Any

from pydantic import BaseModel, Field


class ApprovalDecisionRequest(BaseModel):
    comments: str = Field(min_length=1, max_length=1000)


class ApprovalResponse(BaseModel):
    approval_id: str
    case_id: str
    customer_id: str | None = None
    customer_name: str | None = None
    case_title: str | None = None
    case_message: str | None = None
    issue_category: str | None = None
    action_type: str
    proposed_amount: float | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)
    policy_summary: str | None = None
    policy_sources: list[dict[str, Any]] = Field(default_factory=list)
    status: str
    reviewer: str | None = None
    reviewer_id: str | None = None
    reviewer_comments: str | None = None
    simulated_mode: bool = True
    created_at: str | None = None
    decided_at: str | None = None
