import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Bot,
  CheckCircle2,
  Lock,
  Send,
  Shield,
  User as UserIcon,
} from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { cn, formatDateTime } from "../../lib/utils";
import { api } from "../../services/api";
import type { CaseDetail } from "../../types";

export function CaseDetailPage() {
  const { caseId } = useParams();
  const [data, setData] = useState<CaseDetail | null>(null);
  const [reply, setReply] = useState("");
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    try {
      setData(await api.getCase(caseId));
    } catch (err) {
      setError((err as Error).message || "Failed to load case.");
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!caseId || !reply.trim()) return;
    setSending(true);
    setError(null);
    try {
      setData(await api.postCaseMessage(caseId, reply.trim()));
      setReply("");
    } catch (err) {
      setError((err as Error).message || "Could not send message.");
    } finally {
      setSending(false);
    }
  };

  if (loading) return <Spinner label="Loading case..." />;
  if (error && !data) return <ErrorBanner message={error} />;
  if (!data) return null;

  const isClosed = data.status === "resolved" || data.status === "closed";

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="space-y-1">
        <Link to="/cases" className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to My Support Cases
        </Link>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl font-bold text-white">{data.title}</h1>
          <StatusBadge status={data.status} customerFacing />
        </div>
        <p className="text-xs text-slate-400">
          <span className="font-mono text-cyan-400">{data.case_id}</span> · {data.issue_category}
          {data.issue_type ? ` / ${data.issue_type}` : ""} · Submitted {formatDateTime(data.created_at)}
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      {data.resolution_note && (
        <div className="flex items-start gap-3 rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-4 text-sm text-cyan-100">
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-cyan-400" />
          <div>
            <div className="font-semibold text-cyan-300">Resolution Summary</div>
            <p className="mt-1 whitespace-pre-wrap text-xs sm:text-sm">{data.resolution_note}</p>
          </div>
        </div>
      )}

      <Card className="p-5 space-y-4">
        <h2 className="text-sm font-semibold text-white">Case Updates &amp; Messages</h2>
        <div className="max-h-[420px] space-y-3 overflow-y-auto pr-1">
          {data.messages.map((msg) => (
            <div
              key={msg.message_id}
              className={cn(
                "rounded-xl border p-4 text-sm",
                msg.sender_role === "customer"
                  ? "border-cyan-500/20 bg-cyan-500/[0.06]"
                  : msg.sender_role === "admin"
                    ? "border-violet-500/25 bg-violet-500/[0.06]"
                    : "border-white/[0.07] bg-[#151c24]"
              )}
            >
              <div className="mb-1.5 flex items-center justify-between text-xs text-slate-400">
                <span className="inline-flex items-center gap-1.5 font-semibold text-slate-200">
                  {msg.sender_role === "customer" ? <UserIcon className="h-3.5 w-3.5 text-cyan-400" /> : msg.sender_role === "admin" ? <Shield className="h-3.5 w-3.5 text-violet-300" /> : <Bot className="h-3.5 w-3.5 text-sky-400" />}
                  {msg.sender_role === "customer" ? "You" : msg.sender_role === "admin" ? "Support Team" : "AI Assistant"}
                </span>
                <span>{formatDateTime(msg.created_at)}</span>
              </div>
              <p className="whitespace-pre-wrap text-slate-200">{msg.content}</p>
            </div>
          ))}
        </div>

        {isClosed ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-white/[0.08] bg-[#151c24] px-4 py-3 text-xs text-slate-400">
            <span className="inline-flex items-center gap-2">
              <Lock className="h-4 w-4 shrink-0" />
              This case is {data.status === "closed" ? "closed" : "resolved"} — conversation is read-only.
            </span>
            <Link to="/cases/new" className="font-medium text-cyan-400 hover:underline">
              Raise a new support case →
            </Link>
          </div>
        ) : (
          <form onSubmit={handleReply} className="space-y-3 border-t border-white/[0.08] pt-4">
            <textarea
              rows={3}
              value={reply}
              onChange={(e) => setReply(e.target.value)}
              placeholder="Reply to the support team..."
              className="w-full rounded-lg border px-3.5 py-2.5 text-sm"
            />
            <div className="flex justify-end">
              <Button type="submit" size="sm" loading={sending} disabled={!reply.trim()}>
                <Send className="h-4 w-4" /> Send Reply
              </Button>
            </div>
          </form>
        )}
      </Card>
    </div>
  );
}
