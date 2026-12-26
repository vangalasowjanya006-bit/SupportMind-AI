from typing import Any

from pydantic import BaseModel


class CategoryCount(BaseModel):
    category: str
    count: int


class StatusCount(BaseModel):
    status: str
    count: int


class PriorityCount(BaseModel):
    priority: str
    count: int


class DateTrendPoint(BaseModel):
    date: str
    count: int


class CustomerWorkloadItem(BaseModel):
    customer_id: str
    customer_name: str
    total_cases: int
    open_cases: int
    resolved_cases: int


class ActivityItem(BaseModel):
    event_id: int
    case_id: str | None = None
    actor: str
    actor_role: str
    event_type: str
    details: dict[str, Any] = {}
    created_at: str | None = None


class PendingActionItem(BaseModel):
    item_type: str
    item_id: str
    case_id: str | None = None
    title: str
    status: str
    link: str


class DashboardMetricsResponse(BaseModel):
    total_cases: int
    resolved_cases: int
    open_cases: int
    in_progress_cases: int = 0
    waiting_for_customer_cases: int = 0
    pending_cases: int
    pending_approvals: int
    pending_refunds: int = 0
    pending_recommendations: int = 0
    escalated_cases: int
    closed_cases: int = 0
    high_priority_cases: int = 0
    synthetic_customers: int = 0
    synthetic_cases: int = 0
    public_complaints_count: int = 0
    total_transactions: int = 0
    successful_payments: int = 0
    failed_payments: int = 0
    resolution_rate: float | None = None
    avg_resolution_hours: float | None = None
    total_customers: int
    indexed_documents: int
    issue_distribution: list[CategoryCount] = []
    status_distribution: list[StatusCount] = []
    priority_distribution: list[PriorityCount] = []
    monthly_trends: list[DateTrendPoint] = []
    pending_actions: list[PendingActionItem] = []
    recent_activity: list[ActivityItem] = []


class ReportsOverviewResponse(BaseModel):
    period_label: str
    start_date: str | None = None
    end_date: str | None = None
    total_cases: int
    open_cases: int
    in_progress_cases: int
    waiting_for_customer_cases: int
    pending_approvals: int
    resolved_cases: int
    closed_cases: int
    resolution_rate: float | None = None
    avg_resolution_hours: float | None = None
    resolved_with_duration_count: int = 0
    real_transaction_count: int = 0
    real_transaction_volume: float = 0.0
    sandbox_transaction_count: int = 0
    sandbox_transaction_volume: float = 0.0
    payment_status_breakdown: list[StatusCount] = []
    registrations_trend: list[DateTrendPoint] = []
    refund_status_breakdown: list[StatusCount] = []
    approval_status_breakdown: list[StatusCount] = []
    recommendation_outcomes: list[StatusCount] = []
    cases_by_category: list[CategoryCount] = []
    cases_by_priority: list[PriorityCount] = []
    cases_by_status: list[StatusCount] = []
    creation_trend: list[DateTrendPoint] = []
    resolution_trend: list[DateTrendPoint] = []
    customer_workload: list[CustomerWorkloadItem] = []
