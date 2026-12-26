import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Bot,
  CheckCircle2,
  ClipboardCopy,
  HelpCircle,
  History,
  Landmark,
  Lock,
  RefreshCw,
  Send,
  Shield,
  Sparkles,
  User as UserIcon,
  XCircle,
} from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, ErrorBanner, Spinner, SuccessBanner } from "../../components/ui/Primitives";
import { cn, formatDateTime, humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type { AiRecommendation, CaseDetail } from "../../types";

type DecisionKey = "approve_resolve" | "reject_resolve" | "request_info" | "escalate";

const DECISION_OPTIONS: Array<{
  key: DecisionKey;
  label: string;
  icon: typeof CheckCircle2;
  activeClass: string;
}> = [
  {
    key: "approve_resolve",
    label: "Approve & Resolve",
    icon: CheckCircle2,
    activeClass: "border-cyan-500/60 bg-cyan-500/15 text-cyan-200",
  },
  {
    key: "reject_resolve",
    label: "Reject & Resolve",
    icon: XCircle,
    activeClass: "border-rose-500/60 bg-rose-500/15 text-rose-200",
  },
  {
    key: "request_info",
    label: "Request More Information",
    icon: HelpCircle,
    activeClass: "border-amber-500/60 bg-amber-500/15 text-amber-200",
  },
  {
    key: "escalate",
    label: "Escalate",
    icon: AlertTriangle,
    activeClass: "border-violet-500/60 bg-violet-500/15 text-violet-200",
  },
];

function recommendedActionFor(
  data: CaseDetail,
  rec: AiRecommendation | null
): {
  key: DecisionKey;
  label: string;
  explanation: string;
  copyText: string;
  badgeClass: string;
} {
  const isFraud =
    data.domain === "security_fraud" ||
    `${data.issue_category} ${data.issue_type || ""}`.toLowerCase().includes("fraud");
  const reasoning = (rec?.reasoning || "").trim();
  const action = (rec?.recommended_action || "").toLowerCase();
  const rtype = (rec?.recommendation_type || "").toLowerCase();

  if (isFraud || rtype === "escalate_for_human_review" || action === "escalate") {
    const explanation =
      reasoning ||
      "Risk indicators require specialist human review. Do not confirm fraud or close the case prematurely.";
    return {
      key: "escalate",
      label: "Escalate",
      explanation,
      copyText: `Escalated for specialist human review. ${explanation}`,
      badgeClass: "bg-violet-500/15 text-violet-200 ring-violet-500/35",
    };
  }
  if (
    reasoning.toLowerCase().includes("reject & resolve") ||
    reasoning.toLowerCase().includes("no manual refund required")
  ) {
    return {
      key: "reject_resolve",
      label: "Reject & Resolve",
      explanation: reasoning,
      copyText: reasoning,
      badgeClass: "bg-rose-500/15 text-rose-200 ring-rose-500/35",
    };
  }
  if (
    rtype === "request_more_information" ||
    action === "request_more_information" ||
    (rec && rec.missing_information.length > 0 && rtype !== "recommend_approval")
  ) {
    const explanation =
      reasoning ||
      rec?.missing_information[0] ||
      "Supporting details are missing. Ask the customer for confirmation before resolving.";
    return {
      key: "request_info",
      label: "Request More Information",
      explanation,
      copyText:
        rec?.missing_information[0]
          ? `Before we finalize your case, please confirm the following: ${rec.missing_information[0]}`
          : explanation,
      badgeClass: "bg-amber-500/15 text-amber-200 ring-amber-500/35",
    };
  }
  return {
    key: "approve_resolve",
    label: "Approve & Resolve",
    explanation:
      reasoning ||
      "Verified evidence supports resolving this case with explicit administrator approval.",
    copyText: `Approved and resolved after administrator review. ${reasoning}`.trim(),
    badgeClass: "bg-cyan-500/15 text-cyan-200 ring-cyan-500/35",
  };
}

export function AdminCaseDetailPage() {
  const { caseId } = useParams();
  const [data, setData] = useState<CaseDetail | null>(null);
  const [rec, setRec] = useState<AiRecommendation | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const [suggesting, setSuggesting] = useState(false);
  const [selectedDecision, setSelectedDecision] = useState<DecisionKey>("approve_resolve");
  const [decisionReason, setDecisionReason] = useState("");
  const [deciding, setDeciding] = useState(false);
  const decisionRef = useRef<HTMLTextAreaElement | null>(null);

  const load = useCallback(async () => {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    try {
      const [detail, recs] = await Promise.all([
        api.getCase(caseId),
        api.listRecommendations({ case_id: caseId }).catch(() => [] as AiRecommendation[]),
      ]);
      setData(detail);
      const latestRec = recs[0] || null;
      setRec(latestRec);
      if (latestRec) {
        setSelectedDecision(recommendedActionFor(detail, latestRec).key);
      }
    } catch (err) {
      setError((err as Error).message || "Failed to load case.");
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAnalyze = async () => {
    if (!caseId) return;
    setSuggesting(true);
    setError(null);
    setFeedback(null);
    try {
      await api.aiSuggestCase(caseId);
      await load();
      setFeedback("AI analysis complete. Review the recommendation and Admin Decision below.");
    } catch (err) {
      setError((err as Error).message || "AI analysis failed.");
    } finally {
      setSuggesting(false);
    }
  };

  const handleCopyToDecision = (key: DecisionKey, text: string) => {
    setSelectedDecision(key);
    setDecisionReason(text);
    setFeedback("Copied recommendation into Admin Decision. Review or edit, then click Send Decision.");
    window.setTimeout(() => {
      decisionRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      decisionRef.current?.focus();
    }, 60);
  };

  const handleSendDecision = async () => {
    if (!caseId) return;
    if (selectedDecision !== "approve_resolve" && !decisionReason.trim()) {
      setError("Please enter a clear reason or message before sending this decision.");
      return;
    }
    setDeciding(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await api.applyCaseDecision(caseId, {
        decision: selectedDecision,
        reason: decisionReason.trim(),
      });
      setData(updated);
      setDecisionReason("");
      const recs = await api.listRecommendations({ case_id: caseId }).catch(() => [] as AiRecommendation[]);
      setRec(recs[0] || null);
      setFeedback("Decision saved and customer notified.");
    } catch (err) {
      setError((err as Error).message || "Could not save decision.");
    } finally {
      setDeciding(false);
    }
  };

  if (loading) return <Spinner label="Loading case workspace..." />;
  if (error && !data) return <ErrorBanner message={error} />;
  if (!data) return null;

  const isClosed = data.status === "resolved" || data.status === "closed";
  const isNonFinancial = ["account_auth", "technical", "delivery", "product", "general"].includes(
    data.domain || ""
  );
  const aiRec = rec ? recommendedActionFor(data, rec) : null;
  const loans = data.loans || [];
  const repayments = data.repayments || [];
  const primaryPolicy = data.policy_sources[0] || null;
  const activeOption = DECISION_OPTIONS.find((o) => o.key === selectedDecision)!;

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="space-y-1">
        <Link
          to="/admin/cases"
          className="inline-flex items-center gap-1 text-xs font-medium text-slate-400 hover:text-slate-200"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Support Inbox
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-bold text-white">{data.title}</h1>
          <StatusBadge status={data.status} />
          <StatusBadge status={data.priority} />
          {data.data_source === "synthetic" && (
            <span className="rounded border border-violet-500/30 bg-violet-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-violet-200">
              SYNTHETIC DEMO
            </span>
          )}
        </div>
        <p className="text-xs text-slate-400">
          <span className="font-mono text-cyan-400">{data.case_id}</span> · {data.issue_category}
          {data.issue_type ? ` / ${data.issue_type}` : ""} · Submitted {formatDateTime(data.created_at)}
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {feedback && <SuccessBanner message={feedback} />}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_330px] items-start">
        {/* MAIN COLUMN: Complaint -> Simplified 4-Section AI Analysis -> Admin Decision -> Conversation History (no duplicate composer) */}
        <div className="min-w-0 space-y-5">
          {/* Customer Complaint */}
          <Card className="p-5 space-y-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Customer Complaint
            </h2>
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-100">
              {data.message}
            </p>
          </Card>

          {/* AI Analysis — Simplified into 4 Clear Sections */}
          <Card className="p-5 space-y-4 border-violet-500/25 bg-[#10151b]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-violet-200">
                <Sparkles className="h-4 w-4" />
                AI Case Analysis
              </div>
              {rec && !isClosed && (
                <button
                  type="button"
                  onClick={() => void handleAnalyze()}
                  disabled={suggesting}
                  className="inline-flex items-center gap-1.5 rounded-md border border-white/[0.1] bg-[#151c24] px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-white/[0.08] disabled:opacity-50"
                >
                  <RefreshCw className={cn("h-3.5 w-3.5", suggesting && "animate-spin")} />
                  Re-run Analysis
                </button>
              )}
            </div>

            {!rec ? (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-violet-500/30 bg-[#151c24]/60 px-6 py-11 text-center space-y-3.5">
                <span className="rounded-full border border-violet-500/30 bg-violet-500/15 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-violet-200">
                  Step 1 — Analyze Case
                </span>
                <p className="max-w-md text-xs leading-relaxed text-slate-400">
                  Inspect complaint-relevant records, verify the applicable policy, and generate one clear advisory recommendation for your decision.
                </p>
                <div className="pt-1">
                  <Button
                    variant="gold"
                    size="lg"
                    loading={suggesting}
                    onClick={() => void handleAnalyze()}
                    className="px-7 py-3 text-sm font-semibold shadow-md"
                  >
                    <Sparkles className="h-4 w-4" />
                    Run AI Analysis
                  </Button>
                </div>
              </div>
            ) : (
              <div className="space-y-3.5 text-xs">
                {/* 1. Complaint Summary */}
                <div className="rounded-lg border border-white/[0.07] bg-[#151c24] p-4 space-y-1">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    1. Complaint Summary
                  </div>
                  <p className="text-sm text-slate-100 leading-relaxed">
                    {rec.complaint_summary || data.title}
                  </p>
                </div>

                {/* 2. Verified Evidence */}
                <div className="rounded-lg border border-cyan-500/20 bg-cyan-500/[0.04] p-4 space-y-3">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
                    2. Verified Evidence
                  </div>
                  {rec.verified_facts.length > 0 && (
                    <ul className="list-disc pl-4 space-y-1 text-slate-200">
                      {rec.verified_facts.slice(0, 5).map((fact, idx) => (
                        <li key={idx}>{fact}</li>
                      ))}
                    </ul>
                  )}

                  {!isNonFinancial && loans.length > 0 && (
                    <div className="space-y-2 pt-1">
                      {loans.map((ln) => (
                        <div
                          key={ln.loan_id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-white/[0.08] bg-[#10151b] px-3 py-2 text-[11px]"
                        >
                          <span className="inline-flex items-center gap-1.5 text-slate-200">
                            <Landmark className="h-3.5 w-3.5 text-cyan-400" />
                            <strong className="font-mono text-cyan-300">{ln.loan_id}</strong>{" "}
                            {ln.loan_type} · EMI INR {ln.emi_amount.toLocaleString()} · Next due {ln.next_due_date}
                          </span>
                          <StatusBadge status={ln.status} />
                        </div>
                      ))}
                      {repayments.length > 0 && (
                        <div className="max-h-32 overflow-auto rounded-lg border border-white/[0.06] bg-[#10151b] p-2">
                          <table className="w-full text-left text-[11px]">
                            <thead className="text-slate-400">
                              <tr>
                                <th className="pb-1">Inst #</th>
                                <th className="pb-1">Due Date</th>
                                <th className="pb-1">Amount</th>
                                <th className="pb-1">TX ID</th>
                                <th className="pb-1">Status</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-white/[0.05]">
                              {repayments.map((r) => (
                                <tr key={r.repayment_id}>
                                  <td className="py-1 text-slate-300">#{r.installment_number}</td>
                                  <td className="py-1 text-slate-400">{r.due_date}</td>
                                  <td className="py-1 font-mono text-white">INR {r.amount.toLocaleString()}</td>
                                  <td className="py-1 font-mono text-cyan-400">{r.transaction_id || "—"}</td>
                                  <td className="py-1"><StatusBadge status={r.status} /></td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  )}

                  {!isNonFinancial && data.transactions.length > 0 && (
                    <div className="max-h-40 overflow-auto rounded-lg border border-white/[0.06] bg-[#10151b] p-2">
                      <table className="w-full text-left text-[11px]">
                        <thead className="text-slate-400">
                          <tr>
                            <th className="pb-1.5">TX ID</th>
                            <th className="pb-1.5">Type</th>
                            <th className="pb-1.5">UTR / Ref</th>
                            <th className="pb-1.5">Merchant</th>
                            <th className="pb-1.5">Amount</th>
                            <th className="pb-1.5">Status</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-white/[0.05]">
                          {data.transactions.map((tx) => (
                            <tr key={tx.transaction_id}>
                              <td className="py-1.5 font-mono text-cyan-400 whitespace-nowrap">{tx.transaction_id}</td>
                              <td className="py-1.5 text-slate-200 whitespace-nowrap">{tx.transaction_type}</td>
                              <td className="py-1.5 font-mono text-slate-300 whitespace-nowrap">{tx.reference_id || "—"}</td>
                              <td className="py-1.5 text-slate-400">{tx.merchant_or_beneficiary || "—"}</td>
                              <td className="py-1.5 font-mono text-white whitespace-nowrap">{tx.currency || "INR"} {tx.amount.toLocaleString()}</td>
                              <td className="py-1.5 whitespace-nowrap"><StatusBadge status={tx.status} /></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {rec.missing_information.length > 0 && (
                    <p className="rounded-md border border-amber-500/20 bg-amber-500/[0.06] px-3 py-2 text-[11.5px] text-amber-200">
                      <strong>Missing evidence:</strong> {rec.missing_information[0]}
                    </p>
                  )}
                </div>

                {/* 3. Policy Check */}
                <div className="rounded-lg border border-white/[0.07] bg-[#151c24] p-4 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    <BookOpen className="h-3.5 w-3.5 text-cyan-400" />
                    3. Policy Check
                  </div>
                  {primaryPolicy ? (
                    <>
                      <div className="text-sm font-semibold text-white">{primaryPolicy.title}</div>
                      {primaryPolicy.snippet && (
                        <p className="leading-relaxed text-slate-300">{primaryPolicy.snippet}</p>
                      )}
                    </>
                  ) : (
                    <p className="text-slate-400">
                      No matching policy document was retrieved. Review manually before deciding.
                    </p>
                  )}
                </div>

                {/* 4. AI Recommendation */}
                {aiRec && (
                  <div className="rounded-lg border border-violet-500/30 bg-violet-500/[0.07] p-4 space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-violet-200">
                          4. AI Recommendation (Advisory Only)
                        </span>
                        <span
                          className={cn(
                            "rounded-md px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset",
                            aiRec.badgeClass
                          )}
                        >
                          {aiRec.label}
                        </span>
                      </div>
                      {!isClosed && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => handleCopyToDecision(aiRec.key, aiRec.copyText)}
                        >
                          <ClipboardCopy className="h-3.5 w-3.5" />
                          Copy to Admin Decision
                        </Button>
                      )}
                    </div>
                    <p className="text-sm leading-relaxed text-slate-100">{aiRec.explanation}</p>
                  </div>
                )}
              </div>
            )}
          </Card>

          {/* Admin Decision — Single Unified Action & Send Decision Button */}
          <Card className="p-5 space-y-3.5 border-cyan-500/25">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-white">Admin Decision</h2>
              {isClosed && (
                <span className="inline-flex items-center gap-1 rounded-md bg-cyan-500/15 px-2.5 py-0.5 text-xs font-medium text-cyan-300">
                  <Lock className="h-3 w-3" /> Finalized ({humanizeLabel(data.status)})
                </span>
              )}
            </div>

            {isClosed ? (
              <div className="rounded-lg border border-white/[0.08] bg-[#151c24] p-3.5 text-sm text-slate-300">
                <strong className="text-white">Resolution Note:</strong>{" "}
                {data.resolution_note || "Case resolved."}
              </div>
            ) : (
              <>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {DECISION_OPTIONS.map(({ key, label, icon: Icon, activeClass }) => {
                    const active = selectedDecision === key;
                    return (
                      <button
                        key={key}
                        type="button"
                        onClick={() => setSelectedDecision(key)}
                        className={cn(
                          "flex items-center justify-center gap-1.5 rounded-lg border px-2.5 py-2 text-xs font-medium transition",
                          active
                            ? activeClass
                            : "border-white/[0.08] bg-[#151c24] text-slate-400 hover:border-white/[0.18] hover:text-slate-200"
                        )}
                      >
                        <Icon className="h-3.5 w-3.5 shrink-0" />
                        <span className="truncate">{label}</span>
                      </button>
                    );
                  })}
                </div>

                <textarea
                  ref={decisionRef}
                  rows={3}
                  value={decisionReason}
                  onChange={(e) => setDecisionReason(e.target.value)}
                  placeholder="Enter or edit your decision explanation or customer message..."
                  className="w-full rounded-lg border px-3.5 py-2.5 text-sm"
                />

                <div className="flex flex-wrap items-center justify-between gap-3">
                  <span className="text-xs text-slate-400">
                    Action selected: <strong className="text-white">{activeOption.label}</strong>
                  </span>
                  <Button
                    size="md"
                    loading={deciding}
                    onClick={() => void handleSendDecision()}
                  >
                    <Send className="h-4 w-4" />
                    Send Decision
                  </Button>
                </div>
              </>
            )}
          </Card>

          {/* Conversation History (Read-Only Reference — No Duplicate Reply Composer) */}
          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold text-white">
              Conversation History ({data.messages.length})
            </h2>
            {data.messages.length === 0 ? (
              <p className="text-xs text-slate-400">No messages recorded yet.</p>
            ) : (
              <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
                {data.messages.map((msg) => (
                  <div
                    key={msg.message_id}
                    className={cn(
                      "rounded-lg border p-3 text-sm",
                      msg.sender_role === "customer"
                        ? "border-cyan-500/20 bg-cyan-500/[0.06]"
                        : msg.sender_role === "admin"
                          ? "border-violet-500/25 bg-violet-500/[0.06]"
                          : "border-white/[0.07] bg-[#151c24]"
                    )}
                  >
                    <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
                      <span className="inline-flex items-center gap-1.5 font-semibold text-slate-200">
                        {msg.sender_role === "customer" ? (
                          <UserIcon className="h-3.5 w-3.5 text-cyan-400" />
                        ) : msg.sender_role === "admin" ? (
                          <Shield className="h-3.5 w-3.5 text-violet-300" />
                        ) : (
                          <Bot className="h-3.5 w-3.5 text-sky-400" />
                        )}
                        {msg.sender_role === "customer"
                          ? data.customer?.name || "Customer"
                          : msg.sender_role === "admin"
                            ? "Admin"
                            : "AI Assistant"}
                      </span>
                      <span>{formatDateTime(msg.created_at)}</span>
                    </div>
                    <p className="whitespace-pre-wrap text-slate-200">{msg.content}</p>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* RIGHT SIDEBAR: Customer Info + Audit History */}
        <div className="space-y-4">
          <Card className="p-4 space-y-2.5">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Customer Information
            </h2>
            {data.customer ? (
              <dl className="space-y-1.5 text-xs">
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-400">Name</dt>
                  <dd className="text-white font-medium">{data.customer.name}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-400">Customer ID</dt>
                  <dd className="font-mono text-cyan-400">{data.customer.customer_id}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-400">Email</dt>
                  <dd className="truncate text-slate-300">{data.customer.email || "—"}</dd>
                </div>
                {data.customer.phone && (
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-400">Phone</dt>
                    <dd className="text-slate-300">{data.customer.phone}</dd>
                  </div>
                )}
                {data.customer.account_type && (
                  <div className="flex justify-between gap-2">
                    <dt className="text-slate-400">Account</dt>
                    <dd className="text-slate-200">
                      {data.customer.account_type} ({data.customer.customer_segment || "Retail"})
                    </dd>
                  </div>
                )}
                {data.customer.kyc_status && (
                  <div className="flex items-center justify-between gap-2">
                    <dt className="text-slate-400">KYC Status</dt>
                    <dd><StatusBadge status={data.customer.kyc_status} /></dd>
                  </div>
                )}
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-slate-400">Account Status</dt>
                  <dd><StatusBadge status={data.customer.status} /></dd>
                </div>
              </dl>
            ) : (
              <p className="text-xs text-rose-400">Customer not found.</p>
            )}
          </Card>

          <Card className="p-4 space-y-2.5">
            <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
              <History className="h-3.5 w-3.5 text-slate-400" />
              Audit History ({data.audit_events.length})
            </h2>
            <div className="max-h-60 space-y-2 overflow-y-auto pr-1 text-xs">
              {data.audit_events.map((ev, i) => (
                <div key={i} className="border-l-2 border-cyan-500/35 pl-2.5">
                  <div className="font-medium text-slate-200">{humanizeLabel(ev.event_type)}</div>
                  <div className="text-[10px] text-slate-500">
                    {ev.actor} · {formatDateTime(ev.created_at)}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
