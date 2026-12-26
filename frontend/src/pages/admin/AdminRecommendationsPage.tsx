import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Check,
  CheckSquare,
  ExternalLink,
  HelpCircle,
  Sparkles,
  X,
} from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Pagination,
  Spinner,
} from "../../components/ui/Primitives";
import { formatDateTime, humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type { AiRecommendation } from "../../types";

export function AdminRecommendationsPage() {
  const [items, setItems] = useState<AiRecommendation[]>([]);
  const [sourceFilter, setSourceFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const PAGE_SIZE = 10;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(
        await api.listRecommendations({
          status: statusFilter || undefined,
          data_source: sourceFilter || undefined,
        })
      );
    } catch (err) {
      setError((err as Error).message || "Failed to load AI insights.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, sourceFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const totalPages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pagedItems = items.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Decision Support"
        title="AI Insights"
        description="Structured analyses from the Case Analysis Agent and Recommendation Agent — root cause, verified facts vs claims, missing evidence, risks, and uncertainty."
        actions={
          <>
            <select
              value={sourceFilter}
              onChange={(e) => { setPage(1); setSourceFilter(e.target.value); }}
              className="rounded-lg border px-3.5 py-2.5 text-sm"
              aria-label="Filter by data source"
            >
              <option value="">All Sources</option>
              <option value="real">Real Cases</option>
              <option value="synthetic">Synthetic Demo</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => { setPage(1); setStatusFilter(e.target.value); }}
              className="rounded-lg border px-3.5 py-2.5 text-sm"
              aria-label="Filter by status"
            >
              <option value="">All Statuses</option>
              <option value="pending_review">Pending Review</option>
              <option value="accepted">Accepted</option>
              <option value="overridden">Overridden</option>
              <option value="rejected">Rejected</option>
            </select>
          </>
        }
      />

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card><Spinner label="Loading AI insights..." /></Card>
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Sparkles className="h-5 w-5" />}
          title="No AI analyses match these filters"
          description="Open a case in Support Inbox and click 'Analyze with AI & Policies' to generate a structured recommendation."
        />
      ) : (
        <div className="max-h-[calc(100vh-235px)] space-y-4 overflow-y-auto pr-1">
          {pagedItems.map((rec) => (
            <Card key={rec.recommendation_id} className="space-y-4 p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-teal-300">
                      {rec.recommendation_id}
                    </span>
                    <StatusBadge status={rec.status} />
                    <StatusBadge status={rec.priority_classification || "normal"} />
                    {rec.data_source === "synthetic" && (
                      <span className="rounded border border-[#d4af6a]/30 bg-[#d4af6a]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#e5c78b]">
                        SYNTHETIC DEMO
                      </span>
                    )}
                    {rec.confidence !== null && (
                      <span className="rounded bg-white/[0.06] px-2 py-0.5 font-mono text-[10px] text-slate-300">
                        Confidence: {Math.round(rec.confidence * 100)}%
                      </span>
                    )}
                  </div>
                  <h2 className="text-sm font-semibold text-white">
                    {rec.complaint_summary || rec.case_title || rec.case_id}
                  </h2>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
                    <Link
                      to={`/admin/cases/${rec.case_id}`}
                      className="inline-flex items-center gap-1 font-mono text-teal-400 hover:underline"
                    >
                      {rec.case_id} <ExternalLink className="h-3 w-3" />
                    </Link>
                    <span>· {rec.predicted_category || "General"}</span>
                    <span>· Recommended: <strong className="text-slate-200">{humanizeLabel(rec.recommendation_type)}</strong></span>
                    <span>· {formatDateTime(rec.created_at)}</span>
                  </div>
                </div>
                <Link to="/admin/approvals">
                  <Button size="sm" variant="secondary">
                    <CheckSquare className="h-3.5 w-3.5" />
                    Review in Approvals
                  </Button>
                </Link>
              </div>

              {rec.root_cause_analysis && (
                <div className="rounded-lg border border-white/[0.06] bg-[#182026] px-4 py-3 text-xs">
                  <span className="font-semibold text-slate-200">Root-Cause Analysis: </span>
                  <span className="text-slate-300">{rec.root_cause_analysis}</span>
                </div>
              )}

              <div className="grid gap-3 md:grid-cols-3 text-xs">
                <div className="rounded-lg border border-teal-500/20 bg-teal-500/[0.05] p-3 space-y-1">
                  <div className="font-semibold text-teal-300">Verified Information</div>
                  <ul className="list-disc pl-4 space-y-0.5 text-slate-300">
                    {rec.verified_facts.map((f, i) => <li key={i}>{f}</li>)}
                  </ul>
                </div>
                <div className="rounded-lg border border-white/[0.08] bg-[#182026] p-3 space-y-1">
                  <div className="font-semibold text-slate-200">Customer Claims</div>
                  <ul className="list-disc pl-4 space-y-0.5 text-slate-300">
                    {rec.customer_claims.map((c, i) => <li key={i}>{c}</li>)}
                  </ul>
                </div>
                <div className="rounded-lg border border-[#d4af6a]/25 bg-[#d4af6a]/[0.05] p-3 space-y-1">
                  <div className="font-semibold text-[#e5c78b]">Missing Information</div>
                  {rec.missing_information.length === 0 ? (
                    <p className="text-slate-400">No missing evidence flagged.</p>
                  ) : (
                    <ul className="list-disc pl-4 space-y-0.5 text-slate-300">
                      {rec.missing_information.map((m, i) => <li key={i}>{m}</li>)}
                    </ul>
                  )}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400 border-t border-white/[0.06] pt-2.5">
                <div className="flex flex-wrap items-center gap-2">
                  {(rec.risk_indicators || []).length > 0 && (
                    <span className="inline-flex items-center gap-1 rounded bg-rose-500/10 px-2 py-0.5 text-rose-300">
                      <AlertTriangle className="h-3 w-3" />
                      {rec.risk_indicators?.join(" · ")}
                    </span>
                  )}
                  {rec.policy_sources?.length > 0 && (
                    <span>Policies: {rec.policy_sources.map((p) => p.title).join(", ")}</span>
                  )}
                </div>
                {rec.uncertainty_note && (
                  <span className="inline-flex items-center gap-1 text-[#e5c78b]">
                    <HelpCircle className="h-3 w-3" />
                    {rec.uncertainty_note}
                  </span>
                )}
              </div>
            </Card>
          ))}
          <Card>
            <Pagination
              page={safePage}
              totalPages={totalPages}
              totalItems={items.length}
              pageSize={PAGE_SIZE}
              onPageChange={setPage}
            />
          </Card>
        </div>
      )}
    </div>
  );
}
