import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  FolderOpen,
  Inbox,
  Users,
} from "lucide-react";
import { TestingGuideModal } from "../../components/DemoAccessModals";
import { StatusBadge } from "../../components/StatusBadge";
import { Card, ErrorBanner, PageHeader, Spinner } from "../../components/ui/Primitives";
import { formatRelativeTime, humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type { AiRecommendation, CaseListItem, DashboardMetrics } from "../../types";

export function AdminDashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [recs, setRecs] = useState<AiRecommendation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showTestingGuide, setShowTestingGuide] = useState(false);

  useEffect(() => {
    Promise.all([
      api.getDashboardMetrics(),
      api.listCases(),
      api.listRecommendations({ status: "pending_review" }).catch(() => [] as AiRecommendation[]),
    ])
      .then(([m, c, r]) => {
        setMetrics(m);
        setCases(c);
        setRecs(r);
      })
      .catch((err) => setError((err as Error).message || "Failed to load dashboard."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading dashboard..." />;
  if (error) return <ErrorBanner message={error} />;
  if (!metrics) return null;

  // Exclude recommendations labelled "no_action_required" from genuine admin decision queue
  const actionRecCaseIds = new Set(
    recs.filter((r) => r.recommendation_type !== "no_action_required").map((r) => r.case_id)
  );
  const needsActionCases = cases.filter(
    (c) =>
      c.status === "escalated" ||
      c.status === "awaiting_approval" ||
      (actionRecCaseIds.has(c.case_id) && !["resolved", "closed"].includes(c.status))
  );
  const activeCases = cases.filter((c) =>
    ["open", "under_review", "in_progress", "waiting_for_customer"].includes(c.status)
  );

  const kpis = [
    { label: "Total Customers", value: metrics.total_customers, icon: Users, color: "text-cyan-400", to: "/admin/customers" },
    { label: "Total Support Cases", value: metrics.total_cases, icon: Inbox, color: "text-slate-200", to: "/admin/cases" },
    { label: "Open Cases", value: metrics.open_cases, icon: FolderOpen, color: "text-sky-400", to: "/admin/cases?status=open" },
    { label: "Resolved Cases", value: metrics.resolved_cases, icon: CheckCircle2, color: "text-cyan-300", to: "/admin/cases?status=resolved" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Overview"
        title="Financial Support Dashboard"
        description="Open any support case to inspect verified financial evidence, AI analysis, and make your final decision."
      />

      {/* 4 Focused KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpis.map(({ label, value, icon: Icon, color, to }) => (
          <Link key={label} to={to}>
            <Card className="p-5 transition hover:border-cyan-500/35">
              <div className="flex items-start justify-between gap-2">
                <span className="text-sm font-medium text-slate-400">{label}</span>
                <Icon className={`h-5 w-5 shrink-0 ${color}`} />
              </div>
              <div className="mt-3 font-mono text-3xl font-bold text-white">{value}</div>
            </Card>
          </Link>
        ))}
      </div>

      {/* 3 Focused Operational Sections */}
      <div className="grid gap-5 lg:grid-cols-3">
        {/* Needs Your Action */}
        <Card className="flex flex-col overflow-hidden">
          <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <AlertTriangle className="h-4 w-4 text-violet-300" />
              Needs Your Action ({needsActionCases.length})
            </div>
            <Link to="/admin/cases?status=awaiting_approval" className="text-xs font-medium text-cyan-400 hover:text-cyan-300">
              View all →
            </Link>
          </div>
          <div className="max-h-[380px] divide-y divide-white/[0.06] overflow-y-auto">
            {needsActionCases.length === 0 ? (
              <p className="px-5 py-10 text-center text-sm text-slate-400">
                No cases currently await admin decisions.
              </p>
            ) : (
              needsActionCases.map((c) => (
                <Link key={c.case_id} to={`/admin/cases/${c.case_id}`} className="block px-5 py-3.5 transition hover:bg-white/[0.03]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-cyan-400">{c.case_id}</span>
                    <StatusBadge status={c.priority} />
                  </div>
                  <div className="mt-1 truncate text-sm font-medium text-white">{c.title}</div>
                  <div className="mt-1.5 flex items-center justify-between text-xs">
                    <StatusBadge status={c.status} />
                    <span className="font-medium text-cyan-400">Review Case →</span>
                  </div>
                </Link>
              ))
            )}
          </div>
        </Card>

        {/* Active Support Cases */}
        <Card className="flex flex-col overflow-hidden">
          <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Inbox className="h-4 w-4 text-cyan-400" />
              Active Support Cases ({activeCases.length})
            </div>
            <Link to="/admin/cases" className="text-xs font-medium text-cyan-400 hover:text-cyan-300">
              Inbox →
            </Link>
          </div>
          <div className="max-h-[380px] divide-y divide-white/[0.06] overflow-y-auto">
            {activeCases.length === 0 ? (
              <p className="px-5 py-10 text-center text-sm text-slate-400">No active cases right now.</p>
            ) : (
              activeCases.slice(0, 12).map((c) => (
                <Link key={c.case_id} to={`/admin/cases/${c.case_id}`} className="block px-5 py-3.5 transition hover:bg-white/[0.03]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-slate-300">{c.case_id}</span>
                    <StatusBadge status={c.status} />
                  </div>
                  <div className="mt-1 truncate text-sm font-medium text-slate-100">{c.title}</div>
                  <div className="mt-0.5 flex items-center justify-between text-xs text-slate-400">
                    <span>{c.customer_name || c.customer_id}</span>
                    <StatusBadge status={c.priority} />
                  </div>
                </Link>
              ))
            )}
          </div>
        </Card>

        {/* Recent Activity */}
        <Card className="flex flex-col overflow-hidden">
          <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Activity className="h-4 w-4 text-sky-400" />
              Recent Activity
            </div>
          </div>
          <div className="max-h-[380px] divide-y divide-white/[0.06] overflow-y-auto">
            {metrics.recent_activity.length === 0 ? (
              <p className="px-5 py-10 text-center text-sm text-slate-400">No recent activity.</p>
            ) : (
              metrics.recent_activity.map((ev) => (
                <div key={ev.event_id} className="px-5 py-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-slate-200">{humanizeLabel(ev.event_type)}</span>
                    <span className="shrink-0 text-slate-500">{formatRelativeTime(ev.created_at)}</span>
                  </div>
                  <div className="mt-0.5 flex items-center gap-2 text-slate-400">
                    {ev.case_id && (
                      <Link to={`/admin/cases/${ev.case_id}`} className="font-mono text-cyan-400 hover:underline">
                        {ev.case_id}
                      </Link>
                    )}
                    <span className="truncate">by {ev.actor}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      {/* Testing Guide Section (bottom of Dashboard) */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.08] bg-[#10151b] px-5 py-3.5">
        <div className="flex items-center gap-2.5 text-xs">
          <BookOpen className="h-4 w-4 shrink-0 text-cyan-400" />
          <span className="font-semibold text-slate-200">Testing Guide</span>
          <span className="text-slate-500">Step-by-step walkthrough for demo scenarios TC-01 to TC-05</span>
        </div>
        <button
          type="button"
          onClick={() => setShowTestingGuide(true)}
          className="rounded-lg border border-white/[0.1] bg-[#151c24] px-3 py-1.5 text-xs font-medium text-cyan-300 transition hover:border-cyan-500/40 hover:text-cyan-200"
        >
          Open Testing Guide
        </button>
      </div>

      <TestingGuideModal open={showTestingGuide} onClose={() => setShowTestingGuide(false)} />
    </div>
  );
}
