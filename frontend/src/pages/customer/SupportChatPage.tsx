import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  BookOpen,
  Bot,
  ExternalLink,
  FilePlus2,
  Info,
  MessageSquarePlus,
  Send,
  User as UserIcon,
  X,
} from "lucide-react";
import { Button, Card, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { cn, formatDateTime, formatRelativeTime } from "../../lib/utils";
import { api } from "../../services/api";
import type { ChatMessage, ConversationSummary } from "../../types";

const CASE_CATEGORIES = [
  "Account & Authentication",
  "Technical Support",
  "Billing & Subscription",
  "Product & Service",
  "Delivery & Order Support",
  "Security & Privacy",
  "General Support",
];

export function SupportChatPage() {
  const { conversationId } = useParams();
  const navigate = useNavigate();

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [linkedCaseIds, setLinkedCaseIds] = useState<string[]>([]);
  const [input, setInput] = useState("");
  const [loadingConv, setLoadingConv] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Convert-to-case modal state
  const [convertOpen, setConvertOpen] = useState(false);
  const [caseTitle, setCaseTitle] = useState("");
  const [caseCategory, setCaseCategory] = useState("Billing Issue");
  const [casePriority, setCasePriority] = useState<"low" | "normal" | "high" | "urgent">("normal");
  const [caseDesc, setCaseDesc] = useState("");
  const [converting, setConverting] = useState(false);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadConversations = useCallback(async () => {
    try {
      setConversations(await api.listConversations());
    } catch {
      // Non-fatal sidebar fetch
    }
  }, []);

  const loadConversationDetail = useCallback(async (convId: string) => {
    setLoadingConv(true);
    setError(null);
    try {
      const detail = await api.getConversation(convId);
      setMessages(detail.messages);
      setLinkedCaseIds(detail.linked_case_ids);
      setCaseTitle(detail.title.slice(0, 120));
    } catch (err) {
      setError((err as Error).message || "Failed to load conversation.");
    } finally {
      setLoadingConv(false);
    }
  }, []);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (conversationId) {
      void loadConversationDetail(conversationId);
    } else {
      setMessages([]);
      setLinkedCaseIds([]);
    }
  }, [conversationId, loadConversationDetail]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSend = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || sending) return;

    setInput("");
    setError(null);
    setSending(true);

    const tempMsg: ChatMessage = {
      message_id: `temp-${Date.now()}`,
      conversation_id: conversationId || "new",
      case_id: null,
      sender_role: "customer",
      content: text,
      metadata: {},
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempMsg]);

    try {
      const res = await api.assistantChat({
        message: text,
        conversation_id: conversationId || null,
      });
      await loadConversations();
      if (!conversationId && res.conversation_id) {
        navigate(`/assistant/${res.conversation_id}`, { replace: true });
      }
      await loadConversationDetail(res.conversation_id);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.message_id !== tempMsg.message_id));
      setInput(text);
      setError((err as Error).message || "Failed to contact the AI Assistant.");
    } finally {
      setSending(false);
    }
  };

  const handleConvertToCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!conversationId || !caseTitle.trim()) return;
    setConverting(true);
    setError(null);
    try {
      const created = await api.convertConversationToCase(conversationId, {
        title: caseTitle.trim(),
        category: caseCategory,
        priority: casePriority,
        description: caseDesc.trim() || undefined,
      });
      setConvertOpen(false);
      navigate(`/cases/${created.case_id}`);
    } catch (err) {
      setError((err as Error).message || "Failed to convert conversation into a case.");
    } finally {
      setConverting(false);
    }
  };

  const startNewChat = () => {
    setMessages([]);
    setLinkedCaseIds([]);
    setError(null);
    navigate("/assistant");
  };

  return (
    <div className="grid h-[calc(100vh-8rem)] min-h-[540px] gap-4 lg:grid-cols-[270px_1fr]">
      {/* Sidebar */}
      <aside className="hidden flex-col overflow-hidden rounded-xl border border-white/[0.08] bg-[#10151b] lg:flex">
        <div className="flex items-center justify-between border-b border-white/[0.08] p-3.5">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            History
          </h2>
          <Button size="sm" variant="secondary" onClick={startNewChat}>
            <MessageSquarePlus className="h-3.5 w-3.5" />
            New
          </Button>
        </div>
        <div className="flex-1 space-y-1 overflow-y-auto p-2">
          {conversations.length === 0 ? (
            <p className="px-3 py-8 text-center text-xs text-slate-500">
              No saved conversations yet.
            </p>
          ) : (
            conversations.map((conv) => (
              <Link
                key={conv.conversation_id}
                to={`/assistant/${conv.conversation_id}`}
                className={cn(
                  "block rounded-lg px-3 py-2.5 transition",
                  conv.conversation_id === conversationId
                    ? "bg-teal-500/15 text-teal-200 ring-1 ring-inset ring-teal-500/25"
                    : "text-slate-300 hover:bg-white/[0.04]"
                )}
              >
                <div className="truncate text-xs font-medium">{conv.title}</div>
                <div className="mt-1 flex items-center justify-between text-[10px] text-slate-500">
                  <span>{conv.linked_case_id ? conv.linked_case_id : `${conv.message_count} msgs`}</span>
                  <span>{formatRelativeTime(conv.updated_at)}</span>
                </div>
              </Link>
            ))
          )}
        </div>
      </aside>

      {/* Main chat pane */}
      <section className="flex flex-col overflow-hidden rounded-xl border border-white/[0.08] bg-[#10151b]">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] px-5 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-500/30 bg-cyan-500/15 text-cyan-400">
              <Bot className="h-4 w-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-semibold text-white">AI Support Assistant</h1>
                <span className="rounded-md border border-violet-500/30 bg-violet-500/15 px-1.5 py-0.5 text-[10px] font-medium text-violet-200">
                  {linkedCaseIds[0] ? `Linked: ${linkedCaseIds[0]}` : "Not a formal ticket"}
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                Grounded in your knowledge-base policies · Conversations persist in PostgreSQL
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {linkedCaseIds[0] ? (
              <Link
                to={`/cases/${linkedCaseIds[0]}`}
                className="inline-flex items-center gap-1 rounded-lg border border-teal-500/30 bg-teal-500/10 px-3 py-1.5 text-xs font-medium text-teal-300 hover:bg-teal-500/20"
              >
                Open {linkedCaseIds[0]}
                <ExternalLink className="h-3 w-3" />
              </Link>
            ) : (
              conversationId &&
              messages.length > 0 && (
                <Button size="sm" variant="gold" onClick={() => setConvertOpen(true)}>
                  <FilePlus2 className="h-3.5 w-3.5" />
                  Convert to Support Case
                </Button>
              )
            )}
            <Button size="sm" variant="ghost" onClick={startNewChat} className="lg:hidden">
              New
            </Button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto bg-[#0b0f12]/60 px-4 py-5 sm:px-6">
          {error && (
            <div className="mb-4">
              <ErrorBanner message={error} />
            </div>
          )}

          {loadingConv ? (
            <Spinner label="Loading conversation history..." />
          ) : messages.length === 0 ? (
            <div className="mx-auto flex h-full max-w-lg flex-col items-center justify-center text-center">
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl border border-teal-500/25 bg-teal-500/10 text-teal-400">
                <Bot className="h-6 w-6" />
              </div>
              <h2 className="text-sm font-semibold text-white">
                Ask the AI Support Assistant
              </h2>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                Ask about billing, refunds, account access, or troubleshooting. The assistant
                retrieves relevant policy sections and retains conversation context. When you
                need formal agent review, convert this thread into a real support case.
              </p>
              <div className="mt-5 flex flex-wrap justify-center gap-2">
                {[
                  "What is your refund approval policy?",
                  "Why might a pending charge appear on my account?",
                  "How do I get help with a locked account?",
                ].map((sample) => (
                  <button
                    key={sample}
                    type="button"
                    onClick={() => void handleSend(sample)}
                    className="rounded-lg border border-white/[0.1] bg-[#182026] px-3 py-1.5 text-xs text-slate-300 transition hover:border-teal-500/40 hover:text-teal-300"
                  >
                    {sample}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              {messages.map((msg) => {
                const isCustomer = msg.sender_role === "customer";
                const isSystem = msg.sender_role === "system";
                const meta = msg.metadata || {};

                if (isSystem) {
                  return (
                    <div key={msg.message_id} className="flex justify-center">
                      <span className="rounded-full border border-white/[0.08] bg-[#182026] px-3 py-1 text-[11px] text-slate-400">
                        {msg.content}
                      </span>
                    </div>
                  );
                }

                return (
                  <div
                    key={msg.message_id}
                    className={cn("flex gap-3", isCustomer && "justify-end")}
                  >
                    {!isCustomer && (
                      <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-teal-500/30 bg-teal-500/15 text-teal-400">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    <div className="max-w-[82%] space-y-2 sm:max-w-[75%]">
                      <div
                        className={cn(
                          "rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap",
                          isCustomer
                            ? "rounded-tr-sm bg-teal-500 text-[#051414] font-medium"
                            : "rounded-tl-sm border border-white/[0.08] bg-[#182026] text-slate-200"
                        )}
                      >
                        {msg.content}
                      </div>

                      {!isCustomer && (meta.policy_sources?.length || meta.investigation_summary) && (
                        <div className="space-y-2 rounded-xl border border-white/[0.08] bg-[#12181d] p-3 text-xs">
                          {meta.investigation_summary && (
                            <div className="flex items-start gap-1.5 text-slate-400">
                              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-teal-400" />
                              <span>{meta.investigation_summary}</span>
                            </div>
                          )}

                          {meta.policy_sources && meta.policy_sources.length > 0 && (
                            <div className="border-t border-white/[0.06] pt-2">
                              <div className="mb-1 flex items-center gap-1 font-semibold text-slate-300">
                                <BookOpen className="h-3 w-3 text-teal-400" />
                                Policy References
                              </div>
                              <div className="flex flex-wrap gap-1.5">
                                {meta.policy_sources.map((p, idx) => (
                                  <span
                                    key={`${p.document_id}-${idx}`}
                                    title={p.snippet}
                                    className="rounded-md border border-white/[0.08] bg-[#182026] px-2 py-0.5 text-[11px] text-slate-300"
                                  >
                                    {p.title}
                                    {p.section ? ` · ${p.section}` : ""}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      )}

                      <div
                        className={cn(
                          "px-1 text-[10px] text-slate-500",
                          isCustomer && "text-right"
                        )}
                      >
                        {formatDateTime(msg.created_at)}
                      </div>
                    </div>

                    {isCustomer && (
                      <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/[0.1] bg-[#182026] text-slate-300">
                        <UserIcon className="h-4 w-4" />
                      </div>
                    )}
                  </div>
                );
              })}

              {sending && (
                <div className="flex items-start gap-3">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-teal-500/30 bg-teal-500/15 text-teal-400">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div className="rounded-2xl rounded-tl-sm border border-white/[0.08] bg-[#182026] px-4 py-3 text-xs text-slate-400">
                    Checking policy documents &amp; account context...
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void handleSend();
          }}
          className="border-t border-white/[0.08] bg-[#12181d] p-3 sm:p-4"
        >
          <div className="flex items-end gap-2">
            <textarea
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void handleSend();
                }
              }}
              placeholder="Ask a question or continue your conversation..."
              className="max-h-32 min-h-[42px] flex-1 resize-none rounded-lg border px-3.5 py-2.5 text-sm"
            />
            <Button type="submit" loading={sending} disabled={!input.trim()} className="h-[42px]">
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">Send</span>
            </Button>
          </div>
          <p className="mt-1.5 text-[10px] text-slate-500">
            Assistant replies do not automatically mark formal cases resolved or initiate real financial transfers.
          </p>
        </form>
      </section>

      {/* Convert to Support Case Modal */}
      {convertOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-md space-y-4 p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">Convert to Support Case</h3>
              <button
                onClick={() => setConvertOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-white/[0.06] hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs text-slate-400">
              Creates a real support ticket in the admin inbox and links this entire conversation history.
            </p>
            <form onSubmit={handleConvertToCase} className="space-y-3.5">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">Case Title</label>
                <input
                  required
                  value={caseTitle}
                  onChange={(e) => setCaseTitle(e.target.value)}
                  className="w-full rounded-lg border px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Category</label>
                  <select
                    value={caseCategory}
                    onChange={(e) => setCaseCategory(e.target.value)}
                    className="w-full rounded-lg border px-3 py-2 text-xs"
                  >
                    {CASE_CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Priority</label>
                  <select
                    value={casePriority}
                    onChange={(e) =>
                      setCasePriority(e.target.value as "low" | "normal" | "high" | "urgent")
                    }
                    className="w-full rounded-lg border px-3 py-2 text-xs"
                  >
                    <option value="low">Low</option>
                    <option value="normal">Normal</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">
                  Additional Note (optional)
                </label>
                <textarea
                  rows={3}
                  value={caseDesc}
                  onChange={(e) => setCaseDesc(e.target.value)}
                  placeholder="Optional summary for the support agent..."
                  className="w-full rounded-lg border px-3 py-2 text-xs"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="secondary" onClick={() => setConvertOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" loading={converting}>
                  Create Formal Case
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
