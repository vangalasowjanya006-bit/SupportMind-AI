import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Check,
  CheckSquare,
  ExternalLink,
  HelpCircle,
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

export function AdminApprovalsPage() {
  const [items, setItems] = useState<AiRecommendation[]>([]);
  const [filter, setFilter] = useState("pending_review");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const PAGE_SIZE = 10;
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<{
    rec: AiRecommendation;
    action: "accepted" | "rejected" | "overridden";
    label: string;
    caseNextStatus?: string;
  } | null>(null);
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await api.listRecommendations({ status: filter || undefined }));
    } catch (err) {
      setError((err as Error).message || "Failed to load approval queue.");
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    void load();
  }, [load]);

  const submitDecision = async () => {
    if (!active) return;
    if (active.action === "rejected" && !reason.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await api.reviewRecommendation(active.rec.recommendation_id, {
        status: active.action,
        notes: reason.trim() || `${active.label} by administrator.`,
      });
      if (active.caseNextStatus) {
        await api.updateCase(active.rec.case_id, {
          status: active.caseNextStatus,
          resolution_note: active.caseNextStatus === "resolved" ? reason.trim() : undefined,
          note: reason.trim() || active.label,
        });
      }
      setActive(null);
      setReason("");
      await load();
    } catch (err) {
      setError((err as Error).message || "Failed to record decision.");
    } finally {
      setSaving(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pagedItems = items.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Governance"
        title="Approvals"
        description="Review advisory AI recommendations and record final administrator decisions with permanent audit attribution."
        actions={
          <div className="inline-flex rounded-lg border border-white/[0.08] bg-[#11171c] p-1">
            {[
              { value: "pending_review", label: "Pending" },
              { value: "accepted", label: "Approved" },
              { value: "rejected", label: "Rejected" },
              { value: "overridden", label: "Overridden" },
              { value: "", label: "All" },
            ].map((tab) => (
              <button
                key={tab.value}
                onClick={() => { setPage(1); setFilter(tab.value); }}
                className={`rounded-md px-3.5 py-2 text-xs font-medium transition ${
                  filter === tab.value
                    ? "bg-cyan-600 text-white"
                    : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        }
      />

      <div className="flex items-start gap-2.5 rounded-xl border border-violet-500/25 bg-violet-500/[0.07] px-4 py-3 text-xs text-violet-200">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          <strong>Human-in-the-Loop Policy:</strong> AI recommendations are advisory only. Every approval, rejection, escalation, or resolution requires explicit admin action and is recorded in the immutable audit log.
        </span>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card><Spinner label="Loading approvals..." /></Card>
      ) : items.length === 0 ? (
        <EmptyState
          icon={<CheckSquare className="h-5 w-5" />}
          title={`No ${filter ? humanizeLabel(filter).toLowerCase() : ""} recommendations`.trim()}
          description="Pending AI case recommendations appear here for administrator review."
        />
      ) : (
        <div className="max-h-[calc(100vh-285px)] space-y-3.5 overflow-y-auto pr-1">
          {pagedItems.map((rec) => (
            <Card key={rec.recommendation_id} className="space-y-3 p-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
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
                    <span>· Proposal: <strong className="text-slate-200">{humanizeLabel(rec.recommendation_type)}</strong></span>
                    <span>· {formatDateTime(rec.created_at)}</span>
                  </div>
                </div>

                {rec.status === "pending_review" && (
                  <div className="flex shrink-0 flex-wrap gap-2">
                    <Button
                      size="sm"
                      onClick={() => {
                        setActive({ rec, action: "accepted", label: "Approve & Resolve", caseNextStatus: "resolved" });
                        setReason("");
                      }}
                    >
                      <Check className="h-3.5 w-3.5" />
                      Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setActive({ rec, action: "overridden", label: "Request More Info", caseNextStatus: "waiting_for_customer" });
                        setReason("");
                      }}
                    >
                      <HelpCircle className="h-3.5 w-3.5" />
                      Request Info
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setActive({ rec, action: "overridden", label: "Escalate Case", caseNextStatus: "escalated" });
                        setReason("");
                      }}
                    >
                      Escalate
                    </Button>
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => {
                        setActive({ rec, action: "rejected", label: "Reject Recommendation" });
                        setReason("");
                      }}
                    >
                      <X className="h-3.5 w-3.5" />
                      Reject
                    </Button>
                  </div>
                )}
              </div>

              <p className="text-xs leading-relaxed text-slate-300">{rec.reasoning}</p>

              {rec.reviewed_by && (
                <div className="border-t border-white/[0.06] pt-2.5 text-xs text-slate-400">
                  Decision by <strong className="text-slate-200">{rec.reviewed_by}</strong> on{" "}
                  {formatDateTime(rec.reviewed_at)}
                  {rec.review_notes && (
                    <span className="ml-2 italic text-slate-300">&mdash; &ldquo;{rec.review_notes}&rdquo;</span>
                  )}
                </div>
              )}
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

      {active && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-md space-y-4 p-6">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">{active.label}</h3>
              <button onClick={() => setActive(null)} className="rounded-lg p-1 text-slate-400 hover:bg-white/[0.06]">
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs text-slate-400">
              Case <span className="font-mono text-teal-400">{active.rec.case_id}</span> · Recommendation{" "}
              <span className="font-mono text-slate-200">{active.rec.recommendation_id}</span>
            </p>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Decision Reason / Note {active.action === "rejected" ? "(required)" : ""}
              </label>
              <textarea
                rows={3}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Explain your administrative decision..."
                className="w-full rounded-lg border p-3 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setActive(null)}>
                Cancel
              </Button>
              <Button
                variant={active.action === "rejected" ? "danger" : "primary"}
                disabled={active.action === "rejected" && !reason.trim()}
                loading={saving}
                onClick={() => void submitDecision()}
              >
                Confirm Decision
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
