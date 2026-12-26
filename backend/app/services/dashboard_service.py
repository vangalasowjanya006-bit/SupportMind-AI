from collections import Counter, defaultdict
from datetime import datetime, timezone
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AiRecommendation,
    Approval,
    Customer,
    PublicComplaint,
    RefundRequest,
    SupportCase,
    Transaction,
)
from app.repositories.approval_repo import count_pending_approvals
from app.repositories.customer_repo import count_customers
from app.repositories.knowledge_repo import count_indexed_documents
from app.repositories.support_repo import list_recent_audit_events
from app.schemas.dashboard import (
    ActivityItem,
    CategoryCount,
    CustomerWorkloadItem,
    DashboardMetricsResponse,
    DateTrendPoint,
    PendingActionItem,
    PriorityCount,
    ReportsOverviewResponse,
    StatusCount,
)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _compute_avg_resolution_hours(cases: list[SupportCase]) -> tuple[float | None, int]:
    durations: list[float] = []
    for c in cases:
        if c.status in {"resolved", "closed"} and c.resolved_at and c.created_at:
            start = _ensure_utc(c.created_at)
            end = _ensure_utc(c.resolved_at)
            if start and end and end >= start:
                durations.append((end - start).total_seconds() / 3600.0)
    if not durations:
        return None, 0
    return round(sum(durations) / len(durations), 2), len(durations)


def get_dashboard_metrics(db: Session) -> DashboardMetricsResponse:
    all_cases = list(db.scalars(select(SupportCase)).all())
    status_counts = Counter(c.status for c in all_cases)
    category_counts = Counter(c.issue_category for c in all_cases)
    priority_counts = Counter(c.priority for c in all_cases)
    monthly_counts: dict[str, int] = defaultdict(int)
    for c in all_cases:
        if c.created_at:
            monthly_counts[c.created_at.strftime("%Y-%m")] += 1
    all_customers = list(db.scalars(select(Customer)).all())
    synthetic_customers = sum(1 for cust in all_customers if getattr(cust, "data_source", "real") == "synthetic")
    synthetic_cases = sum(1 for c in all_cases if getattr(c, "data_source", "real") == "synthetic")
    public_complaints_count = len(list(db.scalars(select(PublicComplaint.id)).all()))

    all_txs = list(db.scalars(select(Transaction)).all())
    tx_status_counts = Counter(t.status.lower() for t in all_txs)

    pending_refunds_rows = list(
        db.scalars(select(RefundRequest).where(RefundRequest.status == "pending")).all()
    )
    pending_recs_rows = list(
        db.scalars(
            select(AiRecommendation).where(
                AiRecommendation.status == "pending_review",
                AiRecommendation.recommendation_type != "no_action_required",
            )
        ).all()
    )

    total_cases = len(all_cases)
    resolved_cases = status_counts.get("resolved", 0)
    closed_cases = status_counts.get("closed", 0)
    open_cases = status_counts.get("open", 0)
    in_progress_cases = status_counts.get("in_progress", 0)
    waiting_cases = status_counts.get("waiting_for_customer", 0)
    pending_approvals = count_pending_approvals(db)
    pending_cases = open_cases + in_progress_cases + waiting_cases + status_counts.get("awaiting_approval", 0)
    escalated_cases = status_counts.get("escalated", 0) + status_counts.get("approval_rejected", 0)

    resolution_rate = (
        round(((resolved_cases + closed_cases) / total_cases) * 100, 1)
        if total_cases > 0
        else None
    )
    avg_hours, _ = _compute_avg_resolution_hours(all_cases)

    # Real pending actions requiring admin attention
    pending_actions: list[PendingActionItem] = []
    for c in all_cases:
        if c.status == "open":
            pending_actions.append(
                PendingActionItem(
                    item_type="open_case",
                    item_id=c.case_id,
                    case_id=c.case_id,
                    title=c.title,
                    status=c.status,
                    link=f"/admin/cases/{c.case_id}",
                )
            )
    for rr in pending_refunds_rows:
        pending_actions.append(
            PendingActionItem(
                item_type="refund_request",
                item_id=rr.refund_request_id,
                case_id=rr.case_id,
                title=f"Refund {rr.currency} {float(rr.amount):.2f} ({rr.case_id})",
                status=rr.status,
                link="/admin/approvals",
            )
        )
    for rec in pending_recs_rows:
        pending_actions.append(
            PendingActionItem(
                item_type="ai_recommendation",
                item_id=rec.recommendation_id,
                case_id=rec.case_id,
                title=f"AI Recommendation: {rec.recommendation_type.replace('_', ' ').title()}",
                status=rec.status,
                link="/admin/recommendations",
            )
        )

    recent_events = list_recent_audit_events(db, limit=12)
    activity_items: list[ActivityItem] = []
    for ev in recent_events:
        try:
            details = json.loads(ev.details_json) if ev.details_json else {}
        except (json.JSONDecodeError, TypeError):
            details = {}
        activity_items.append(
            ActivityItem(
                event_id=ev.id,
                case_id=ev.case_id,
                actor=ev.actor,
                actor_role=ev.actor_role,
                event_type=ev.event_type,
                details=details,
                created_at=ev.created_at.isoformat() if ev.created_at else None,
            )
        )

    return DashboardMetricsResponse(
        total_cases=total_cases,
        resolved_cases=resolved_cases + closed_cases,
        open_cases=open_cases,
        in_progress_cases=in_progress_cases,
        waiting_for_customer_cases=waiting_cases,
        pending_cases=pending_cases,
        pending_approvals=pending_approvals,
        pending_refunds=len(pending_refunds_rows),
        pending_recommendations=len(pending_recs_rows),
        escalated_cases=escalated_cases,
        closed_cases=closed_cases,
        high_priority_cases=priority_counts.get("high", 0) + priority_counts.get("urgent", 0),
        synthetic_customers=synthetic_customers,
        synthetic_cases=synthetic_cases,
        public_complaints_count=public_complaints_count,
        total_transactions=len(all_txs),
        successful_payments=tx_status_counts.get("completed", 0) + tx_status_counts.get("successful", 0),
        failed_payments=tx_status_counts.get("failed", 0),
        resolution_rate=resolution_rate,
        avg_resolution_hours=avg_hours,
        total_customers=len(all_customers),
        indexed_documents=count_indexed_documents(db),
        issue_distribution=[
            CategoryCount(category=cat, count=cnt)
            for cat, cnt in category_counts.most_common()
        ],
        status_distribution=[
            StatusCount(status=s, count=cnt)
            for s, cnt in status_counts.most_common()
        ],
        priority_distribution=[
            PriorityCount(priority=p, count=cnt)
            for p, cnt in priority_counts.most_common()
        ],
        monthly_trends=[
            DateTrendPoint(date=m, count=cnt)
            for m, cnt in sorted(monthly_counts.items())
        ],
        pending_actions=pending_actions[:10],
        recent_activity=activity_items,
    )


def get_reports_overview(
    db: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    period_label: str = "All Time",
) -> ReportsOverviewResponse:
    case_stmt = select(SupportCase)
    cust_stmt = select(Customer)
    tx_stmt = select(Transaction)
    rr_stmt = select(RefundRequest)
    apr_stmt = select(Approval)
    rec_stmt = select(AiRecommendation)

    if start_date:
        case_stmt = case_stmt.where(SupportCase.created_at >= start_date)
        cust_stmt = cust_stmt.where(Customer.created_at >= start_date)
        tx_stmt = tx_stmt.where(Transaction.created_at >= start_date)
        rr_stmt = rr_stmt.where(RefundRequest.created_at >= start_date)
        apr_stmt = apr_stmt.where(Approval.created_at >= start_date)
        rec_stmt = rec_stmt.where(AiRecommendation.created_at >= start_date)
    if end_date:
        case_stmt = case_stmt.where(SupportCase.created_at <= end_date)
        cust_stmt = cust_stmt.where(Customer.created_at <= end_date)
        tx_stmt = tx_stmt.where(Transaction.created_at <= end_date)
        rr_stmt = rr_stmt.where(RefundRequest.created_at <= end_date)
        apr_stmt = apr_stmt.where(Approval.created_at <= end_date)
        rec_stmt = rec_stmt.where(AiRecommendation.created_at <= end_date)

    cases = list(db.scalars(case_stmt.order_by(SupportCase.created_at.asc())).all())
    customers = list(db.scalars(cust_stmt).all())
    txs = list(db.scalars(tx_stmt).all())
    refunds = list(db.scalars(rr_stmt).all())
    approvals = list(db.scalars(apr_stmt).all())
    recs = list(db.scalars(rec_stmt).all())

    status_counts = Counter(c.status for c in cases)
    cat_counts = Counter(c.issue_category for c in cases)
    prio_counts = Counter(c.priority for c in cases)

    reg_by_day: Counter[str] = Counter()
    for cust in customers:
        if cust.created_at:
            reg_by_day[cust.created_at.strftime("%Y-%m-%d")] += 1

    real_tx_count = 0
    real_tx_vol = 0.0
    sandbox_tx_count = 0
    sandbox_tx_vol = 0.0
    tx_status_counts: Counter[str] = Counter()
    for tx in txs:
        tx_status_counts[tx.status] += 1
        if tx.is_sandbox:
            sandbox_tx_count += 1
            sandbox_tx_vol += float(tx.amount)
        else:
            real_tx_count += 1
            real_tx_vol += float(tx.amount)

    creation_by_day: Counter[str] = Counter()
    resolution_by_day: Counter[str] = Counter()
    workload_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "open": 0, "resolved": 0}
    )

    for c in cases:
        if c.created_at:
            creation_by_day[c.created_at.strftime("%Y-%m-%d")] += 1
        if c.status in {"resolved", "closed"} and c.resolved_at:
            resolution_by_day[c.resolved_at.strftime("%Y-%m-%d")] += 1
        entry = workload_map[c.customer_id]
        entry["total"] += 1
        if c.status in {"resolved", "closed"}:
            entry["resolved"] += 1
        else:
            entry["open"] += 1

    customer_names: dict[str, str] = {}
    if workload_map:
        cust_rows = db.execute(
            select(Customer.customer_id, Customer.name).where(
                Customer.customer_id.in_(list(workload_map.keys()))
            )
        ).all()
        customer_names = {cid: name for cid, name in cust_rows}

    total_cases = len(cases)
    resolved_only = status_counts.get("resolved", 0)
    closed_only = status_counts.get("closed", 0)
    avg_hours, dur_count = _compute_avg_resolution_hours(cases)
    resolution_rate = (
        round(((resolved_only + closed_only) / total_cases) * 100, 1)
        if total_cases > 0
        else None
    )

    return ReportsOverviewResponse(
        period_label=period_label,
        start_date=start_date.date().isoformat() if start_date else None,
        end_date=end_date.date().isoformat() if end_date else None,
        total_cases=total_cases,
        open_cases=status_counts.get("open", 0),
        in_progress_cases=status_counts.get("in_progress", 0),
        waiting_for_customer_cases=status_counts.get("waiting_for_customer", 0),
        pending_approvals=count_pending_approvals(db),
        resolved_cases=resolved_only,
        closed_cases=closed_only,
        resolution_rate=resolution_rate,
        avg_resolution_hours=avg_hours,
        resolved_with_duration_count=dur_count,
        real_transaction_count=real_tx_count,
        real_transaction_volume=round(real_tx_vol, 2),
        sandbox_transaction_count=sandbox_tx_count,
        sandbox_transaction_volume=round(sandbox_tx_vol, 2),
        payment_status_breakdown=[
            StatusCount(status=s, count=cnt)
            for s, cnt in tx_status_counts.most_common()
        ],
        registrations_trend=[
            DateTrendPoint(date=d, count=cnt)
            for d, cnt in sorted(reg_by_day.items())
        ],
        refund_status_breakdown=[
            StatusCount(status=s, count=cnt)
            for s, cnt in Counter(r.status for r in refunds).most_common()
        ],
        approval_status_breakdown=[
            StatusCount(status=s, count=cnt)
            for s, cnt in Counter(a.status for a in approvals).most_common()
        ],
        recommendation_outcomes=[
            StatusCount(status=s, count=cnt)
            for s, cnt in Counter(r.recommendation_type for r in recs).most_common()
        ],
        cases_by_category=[
            CategoryCount(category=cat, count=cnt)
            for cat, cnt in cat_counts.most_common()
        ],
        cases_by_priority=[
            PriorityCount(priority=prio, count=cnt)
            for prio, cnt in prio_counts.most_common()
        ],
        cases_by_status=[
            StatusCount(status=s, count=cnt)
            for s, cnt in status_counts.most_common()
        ],
        creation_trend=[
            DateTrendPoint(date=d, count=cnt)
            for d, cnt in sorted(creation_by_day.items())
        ],
        resolution_trend=[
            DateTrendPoint(date=d, count=cnt)
            for d, cnt in sorted(resolution_by_day.items())
        ],
        customer_workload=[
            CustomerWorkloadItem(
                customer_id=cid,
                customer_name=customer_names.get(cid, cid),
                total_cases=vals["total"],
                open_cases=vals["open"],
                resolved_cases=vals["resolved"],
            )
            for cid, vals in sorted(
                workload_map.items(), key=lambda x: x[1]["total"], reverse=True
            )
        ],
    )
