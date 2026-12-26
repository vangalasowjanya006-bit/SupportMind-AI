import React, { useEffect, useState } from "react";
import {
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  KeyRound,
  Search,
  Shield,
  User as UserIcon,
  X,
} from "lucide-react";
import { Button, ErrorBanner, Spinner } from "./ui/Primitives";
import { cn } from "../lib/utils";
import { api } from "../services/api";

function CopyButton({ value, label = "Copy" }: { value: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  const handle = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore clipboard errors
    }
  };
  return (
    <button
      type="button"
      onClick={() => void handle()}
      title={label}
      className="inline-flex items-center gap-1 rounded-md border border-white/[0.1] bg-[#151c24] px-2 py-1 text-[11px] font-medium text-slate-300 transition hover:border-cyan-500/40 hover:text-cyan-300"
    >
      {copied ? <Check className="h-3 w-3 text-cyan-400" /> : <Copy className="h-3 w-3" />}
      {copied ? "Copied" : label}
    </button>
  );
}

/** Lightweight structured markdown block renderer (tables, lists, code blocks, inline bold/code) */
const INLINE_STATUS_COLORS: Record<string, string> = {
  failed: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  escalated: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  urgent: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  pending: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  waiting_for_customer: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  awaiting_approval: "bg-violet-500/15 text-violet-300 ring-violet-500/30",
  in_progress: "bg-sky-500/15 text-sky-300 ring-sky-500/30",
  open: "bg-sky-500/15 text-sky-300 ring-sky-500/30",
  successful: "bg-emerald-500/15 text-emerald-300 ring-emerald-500/30",
  paid: "bg-emerald-500/15 text-emerald-300 ring-emerald-500/30",
  resolved: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  verified: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  closed: "bg-slate-600/30 text-slate-300 ring-slate-500/30",
  accepted: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
};

const SCENARIO_ACCENTS: Record<
  string,
  {
    shortTitle: string;
    tabActive: string;
    badge: string;
    heading: string;
    dot: string;
    banner: string;
  }
> = {
  "TC-01": {
    shortTitle: "Failed UPI",
    tabActive: "border-cyan-400/70 bg-cyan-500/12 text-white shadow-sm",
    badge: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
    heading: "text-cyan-300",
    dot: "bg-cyan-400",
    banner: "border-cyan-500/25 bg-cyan-500/[0.05]",
  },
  "TC-02": {
    shortTitle: "Refund Pending",
    tabActive: "border-teal-400/70 bg-teal-500/12 text-white shadow-sm",
    badge: "bg-teal-500/15 text-teal-300 ring-teal-500/30",
    heading: "text-teal-300",
    dot: "bg-teal-400",
    banner: "border-teal-500/25 bg-teal-500/[0.05]",
  },
  "TC-03": {
    shortTitle: "Duplicate Pay",
    tabActive: "border-violet-400/70 bg-violet-500/12 text-white shadow-sm",
    badge: "bg-violet-500/15 text-violet-300 ring-violet-500/30",
    heading: "text-violet-300",
    dot: "bg-violet-400",
    banner: "border-violet-500/25 bg-violet-500/[0.05]",
  },
  "TC-04": {
    shortTitle: "Loan / EMI",
    tabActive: "border-sky-400/70 bg-sky-500/12 text-white shadow-sm",
    badge: "bg-sky-500/15 text-sky-300 ring-sky-500/30",
    heading: "text-sky-300",
    dot: "bg-sky-400",
    banner: "border-sky-500/25 bg-sky-500/[0.05]",
  },
  "TC-05": {
    shortTitle: "Suspicious Txn",
    tabActive: "border-rose-400/70 bg-rose-500/12 text-white shadow-sm",
    badge: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
    heading: "text-rose-300",
    dot: "bg-rose-400",
    banner: "border-rose-500/25 bg-rose-500/[0.05]",
  },
};

function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      const inner = part.slice(2, -2);
      const statusCls = INLINE_STATUS_COLORS[inner.toLowerCase()];
      if (statusCls) {
        return (
          <span
            key={idx}
            className={cn(
              "inline-flex items-center rounded px-1.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset",
              statusCls
            )}
          >
            {inner}
          </span>
        );
      }
      return (
        <strong key={idx} className="font-semibold text-white">
          {inner}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      const inner = part.slice(1, -1);
      const statusCls = INLINE_STATUS_COLORS[inner.toLowerCase()];
      if (statusCls) {
        return (
          <span
            key={idx}
            className={cn(
              "inline-flex items-center rounded px-1.5 py-0.5 font-mono text-[11px] font-medium ring-1 ring-inset",
              statusCls
            )}
          >
            {inner}
          </span>
        );
      }
      return (
        <code
          key={idx}
          className="rounded bg-white/[0.07] px-1.5 py-0.5 font-mono text-[11px] text-slate-100"
        >
          {inner}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={idx} className="italic text-slate-300">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function StructuredMarkdown({ content }: { content: string }) {
  if (!content.trim()) return null;

  const lines = content.split("\n");
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i++;
      continue;
    }

    // Fenced code block (copyable sample message!)
    if (trimmed.startsWith("```")) {
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++; // skip closing ```
      const codeText = codeLines.join("\n").trim();
      blocks.push(
        <div
          key={`code-${i}`}
          className="my-1.5 rounded-md border border-white/[0.08] bg-[#131820] px-3.5 py-2.5 space-y-1.5"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-medium text-slate-400">
              Sample message
            </span>
            <CopyButton value={codeText} label="Copy" />
          </div>
          <p className="whitespace-pre-wrap text-[12.5px] leading-relaxed text-slate-200">{codeText}</p>
        </div>
      );
      continue;
    }

    // Blockquote note (minimal monochrome)
    if (trimmed.startsWith("> ")) {
      const quoteLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith("> ")) {
        quoteLines.push(lines[i].trim().slice(2));
        i++;
      }
      blocks.push(
        <p
          key={`q-${i}`}
          className="border-l-2 border-white/[0.16] pl-3 text-[12.5px] leading-relaxed text-slate-400"
        >
          {renderInline(quoteLines.join(" "))}
        </p>
      );
      continue;
    }

    // Markdown table (clean minimal hairline rows)
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|") && lines[i].trim().endsWith("|")) {
        const cells = lines[i]
          .trim()
          .slice(1, -1)
          .split("|")
          .map((c) => c.trim());
        const isSep = cells.every((c) => /^:?-{2,}:?$/.test(c));
        if (!isSep) rows.push(cells);
        i++;
      }
      if (rows.length > 0) {
        blocks.push(
          <div key={`tbl-${i}`} className="my-1.5 overflow-x-auto">
            <table className="w-full border-collapse text-left text-[12.5px]">
              <thead>
                <tr className="border-b border-white/[0.12] text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                  {rows[0].map((cell, ci) => (
                    <th key={ci} className="px-3 py-2 font-medium">
                      {renderInline(cell)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {rows.slice(1).map((row, ri) => (
                  <tr key={ri}>
                    {row.map((cell, ci) => (
                      <td key={ci} className="px-3 py-2 text-slate-200 align-top">
                        {renderInline(cell)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      }
      continue;
    }

    // Checklist / Bullet list (minimal monochrome)
    if (trimmed.startsWith("- ")) {
      const items: string[] = [];
      while (i < lines.length && (lines[i].trim().startsWith("- ") || lines[i].startsWith("  "))) {
        if (lines[i].trim().startsWith("- ")) {
          items.push(lines[i].trim().slice(2));
        } else if (items.length > 0 && lines[i].trim()) {
          items[items.length - 1] += ` ${lines[i].trim()}`;
        }
        i++;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="space-y-1.5 text-[12.5px] leading-relaxed text-slate-300">
          {items.map((it, idx) => {
            if (it.startsWith("[ ] ")) {
              return (
                <li key={idx} className="flex items-start gap-2.5">
                  <span className="mt-[3px] h-3.5 w-3.5 shrink-0 rounded-[3px] border border-slate-500/70" />
                  <span>{renderInline(it.slice(4))}</span>
                </li>
              );
            }
            return (
              <li key={idx} className="flex items-start gap-2.5">
                <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-slate-500" />
                <span>{renderInline(it)}</span>
              </li>
            );
          })}
        </ul>
      );
      continue;
    }

    // Numbered list (clean tabular numerals, no colored pills)
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: { num: string; text: string }[] = [];
      while (i < lines.length && (/^\d+\.\s+/.test(lines[i].trim()) || lines[i].startsWith("   "))) {
        const t = lines[i].trim();
        const m = t.match(/^(\d+)\.\s+(.*)$/);
        if (m) {
          items.push({ num: m[1], text: m[2] });
        } else if (items.length > 0 && t && !t.startsWith("```")) {
          items[items.length - 1].text += ` ${t}`;
        } else {
          break;
        }
        i++;
      }
      blocks.push(
        <ol key={`ol-${i}`} className="space-y-2 text-[12.5px] leading-relaxed text-slate-300">
          {items.map((it, idx) => (
            <li key={idx} className="flex items-start gap-2.5">
              <span className="w-5 shrink-0 pt-[1px] text-right font-mono text-[12px] tabular-nums text-slate-500">
                {it.num}.
              </span>
              <span>{renderInline(it.text)}</span>
            </li>
          ))}
        </ol>
      );
      continue;
    }

    // Paragraph
    blocks.push(
      <p key={`p-${i}`} className="text-[12.5px] leading-relaxed text-slate-300">
        {renderInline(trimmed)}
      </p>
    );
    i++;
  }

  return <div className="space-y-2.5">{blocks}</div>;
}

export function DemoAccountsModal({
  open,
  onClose,
  onSelectAccount,
}: {
  open: boolean;
  onClose: () => void;
  onSelectAccount: (email: string, password: string) => void;
}) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<Awaited<ReturnType<typeof api.getDemoAccounts>> | null>(null);
  const [showMore, setShowMore] = useState(false);
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setError(null);
    setSearch("");
    api
      .getDemoAccounts()
      .then(setData)
      .catch((err) => setError((err as Error).message || "Demo accounts are unavailable."))
      .finally(() => setLoading(false));
  }, [open]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="flex max-h-[86vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-white/[0.1] bg-[#10151b] shadow-2xl">
        <div className="flex items-center justify-between border-b border-white/[0.08] px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-300">
              <KeyRound className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Demo Accounts</h2>
              <p className="text-[11px] text-slate-400">
                Synthetic demo credentials grouped by testing scenario (local demo only).
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.08] hover:text-white"
            aria-label="Close"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-6">
          {loading ? (
            <Spinner label="Loading demo accounts..." />
          ) : error ? (
            <ErrorBanner message={error} />
          ) : !data ? null : (
            <>
              {/* Search bar across all synthetic demo customers */}
              <div className="relative">
                <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search demo customers by name, Customer ID, or email..."
                  aria-label="Search demo customers"
                  className="w-full rounded-lg border border-white/[0.1] bg-[#0c1116] py-2.5 pl-10 pr-9 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-500/50 focus:outline-none"
                />
                {search && (
                  <button
                    type="button"
                    onClick={() => setSearch("")}
                    aria-label="Clear search"
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:text-white"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>

              {search.trim() ? (
                (() => {
                  const q = search.trim().toLowerCase();
                  const allCustomers: Array<{
                    customer_id: string;
                    full_name: string;
                    email: string;
                    password: string;
                    scenario_id?: string;
                    scenario_name?: string;
                  }> = [...data.scenario_customers, ...data.other_customers];
                  const matches = allCustomers.filter(
                    (c) =>
                      c.full_name.toLowerCase().includes(q) ||
                      c.customer_id.toLowerCase().includes(q) ||
                      c.email.toLowerCase().includes(q)
                  );
                  return (
                    <div className="space-y-2.5">
                      <div className="text-xs text-slate-400">
                        {matches.length} matching demo customer{matches.length === 1 ? "" : "s"}
                      </div>
                      {matches.length === 0 ? (
                        <div className="rounded-xl border border-white/[0.08] bg-[#151c24] px-4 py-6 text-center text-xs text-slate-400">
                          No synthetic demo customer matches &ldquo;{search.trim()}&rdquo;.
                        </div>
                      ) : (
                        <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
                          {matches.map((acc) => (
                            <div
                              key={acc.customer_id}
                              className="rounded-xl border border-white/[0.08] bg-[#151c24] p-4 space-y-2.5"
                            >
                              <div className="flex flex-wrap items-start justify-between gap-2">
                                <div>
                                  <div className="flex flex-wrap items-center gap-2">
                                    <span className="font-mono text-xs font-semibold text-cyan-400">
                                      {acc.customer_id}
                                    </span>
                                    <span className="text-sm font-semibold text-white">
                                      {acc.full_name}
                                    </span>
                                    {acc.scenario_id && (
                                      <span className="rounded bg-cyan-500/15 px-2 py-0.5 text-[10px] font-bold text-cyan-300">
                                        {acc.scenario_id} · {acc.scenario_name}
                                      </span>
                                    )}
                                  </div>
                                </div>
                                <Button
                                  size="sm"
                                  onClick={() => {
                                    onSelectAccount(acc.email, acc.password);
                                    onClose();
                                  }}
                                >
                                  Use Account
                                </Button>
                              </div>
                              <div className="grid gap-2 sm:grid-cols-2 text-xs">
                                <div className="flex items-center justify-between gap-2 rounded-lg bg-[#0c1116] px-3 py-2">
                                  <span className="truncate font-mono text-cyan-300">{acc.email}</span>
                                  <CopyButton value={acc.email} label="Email" />
                                </div>
                                <div className="flex items-center justify-between gap-2 rounded-lg bg-[#0c1116] px-3 py-2">
                                  <span className="truncate font-mono text-slate-200">{acc.password}</span>
                                  <CopyButton value={acc.password} label="Pass" />
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })()
              ) : (
                <>
                  {/* Admin Demo Account */}
              <div className="space-y-2.5">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-violet-300">
                  <Shield className="h-3.5 w-3.5" />
                  Admin Demo Account
                </div>
                <div className="flex flex-col gap-3 rounded-xl border border-violet-500/25 bg-violet-500/[0.06] p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="space-y-1 text-xs">
                    <div className="font-semibold text-white">SupportMindAI Admin</div>
                    <div className="flex flex-wrap items-center gap-2 text-slate-300">
                      <span>Email:</span>
                      <code className="rounded bg-[#0c1116] px-2 py-0.5 font-mono text-cyan-300">
                        {data.admin.email}
                      </code>
                      <CopyButton value={data.admin.email} label="Copy email" />
                    </div>
                    {data.admin.password ? (
                      <div className="flex flex-wrap items-center gap-2 text-slate-300">
                        <span>Password:</span>
                        <code className="rounded bg-[#0c1116] px-2 py-0.5 font-mono text-slate-200">
                          {data.admin.password}
                        </code>
                        <CopyButton value={data.admin.password} label="Copy password" />
                      </div>
                    ) : (
                      <div className="text-[11px] text-amber-300">
                        Configure DEMO_ADMIN_PASSWORD in your local .env file.
                      </div>
                    )}
                  </div>
                  {data.admin.password && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        onSelectAccount(data.admin.email, data.admin.password!);
                        onClose();
                      }}
                    >
                      Use Admin Login
                    </Button>
                  )}
                </div>
              </div>

              {/* 5 Testing Scenario Customer Demo Accounts */}
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-cyan-300">
                  <UserIcon className="h-3.5 w-3.5" />
                  Customer Demo Accounts — Testing Guide Scenarios
                </div>
                <div className="space-y-2.5">
                  {data.scenario_customers.map((acc) => (
                    <div
                      key={acc.customer_id}
                      className="rounded-xl border border-white/[0.08] bg-[#151c24] p-4 space-y-2.5"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="rounded bg-cyan-500/15 px-2 py-0.5 text-[10px] font-bold text-cyan-300">
                              {acc.scenario_id}
                            </span>
                            <span className="text-sm font-semibold text-white">
                              {acc.scenario_name}
                            </span>
                          </div>
                          <div className="mt-1 text-xs text-slate-400">
                            {acc.full_name} (<span className="font-mono text-slate-300">{acc.customer_id}</span>) ·{" "}
                            <span className="text-slate-300">{acc.case_ref}</span>
                          </div>
                        </div>
                        <Button
                          size="sm"
                          onClick={() => {
                            onSelectAccount(acc.email, acc.password);
                            onClose();
                          }}
                        >
                          Use Account
                        </Button>
                      </div>
                      <div className="grid gap-2 sm:grid-cols-2 text-xs">
                        <div className="flex items-center justify-between gap-2 rounded-lg bg-[#0c1116] px-3 py-2">
                          <span className="truncate font-mono text-cyan-300">{acc.email}</span>
                          <CopyButton value={acc.email} label="Email" />
                        </div>
                        <div className="flex items-center justify-between gap-2 rounded-lg bg-[#0c1116] px-3 py-2">
                          <span className="truncate font-mono text-slate-200">{acc.password}</span>
                          <CopyButton value={acc.password} label="Pass" />
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Optional expandable extra synthetic accounts */}
              {data.other_customers.length > 0 && (
                <div className="rounded-xl border border-white/[0.08] bg-[#131920] overflow-hidden">
                  <button
                    type="button"
                    onClick={() => setShowMore((p) => !p)}
                    className="flex w-full items-center justify-between px-4 py-3 text-xs font-medium text-slate-300 hover:bg-white/[0.04]"
                  >
                    <span>
                      Additional Synthetic Customers ({data.other_customers.length} of{" "}
                      {data.total_demo_customers})
                    </span>
                    {showMore ? (
                      <ChevronDown className="h-4 w-4 text-slate-400" />
                    ) : (
                      <ChevronRight className="h-4 w-4 text-slate-400" />
                    )}
                  </button>
                  {showMore && (
                    <div className="max-h-60 divide-y divide-white/[0.06] overflow-y-auto border-t border-white/[0.08]">
                      {data.other_customers.map((c) => (
                        <div
                          key={c.customer_id}
                          className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                        >
                          <div className="min-w-0">
                            <span className="font-mono text-cyan-400">{c.customer_id}</span>{" "}
                            <span className="font-medium text-slate-200">{c.full_name}</span>
                            <div className="truncate font-mono text-[11px] text-slate-400">
                              {c.email}
                            </div>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <CopyButton value={c.password} label="Pass" />
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => {
                                onSelectAccount(c.email, c.password);
                                onClose();
                              }}
                            >
                              Fill
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export function TestingGuideModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [guide, setGuide] = useState<Awaited<ReturnType<typeof api.getDemoTestingGuide>> | null>(
    null
  );
  const [adminCreds, setAdminCreds] = useState<{ email: string; password: string | null } | null>(
    null
  );
  const [activeId, setActiveId] = useState<string>("");
  const [showStatusMap, setShowStatusMap] = useState(false);

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setError(null);
    setAdminCreds(null);
    api
      .getDemoTestingGuide()
      .then((res) => {
        setGuide(res);
        if (res.scenarios.length > 0) setActiveId(res.scenarios[0].id);
        if (res.demo_accounts_enabled) {
          api
            .getDemoAccounts()
            .then((accounts) => {
              if (accounts?.admin) {
                setAdminCreds({
                  email: accounts.admin.email,
                  password: accounts.admin.password,
                });
              }
            })
            .catch(() => setAdminCreds(null));
        }
      })
      .catch((err) => setError((err as Error).message || "Testing guide could not be loaded."))
      .finally(() => setLoading(false));
  }, [open]);

  if (!open) return null;

  const activeScenario = guide?.scenarios.find((s) => s.id === activeId) || guide?.scenarios[0];
  const accent =
    SCENARIO_ACCENTS[activeScenario?.id || "TC-01"] || SCENARIO_ACCENTS["TC-01"];

  const InfoCard = ({
    title,
    content,
    headingClass = "text-slate-200",
  }: {
    title: string;
    content: string;
    headingClass?: string;
  }) => {
    if (!content?.trim()) return null;
    return (
      <div className="rounded-xl border border-white/[0.08] bg-[#121821] p-4 sm:p-5 space-y-2.5">
        <h4 className={cn("text-xs font-semibold uppercase tracking-wider", headingClass)}>
          {title}
        </h4>
        <StructuredMarkdown content={content} />
      </div>
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-3 sm:p-5 backdrop-blur-sm">
      <style>{`
        @keyframes tgFadeIn {
          from { opacity: 0; transform: translateY(6px); }
          to { opacity: 1; transform: translateY(0); }
        }
      `}</style>
      <div className="flex max-h-[92vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border border-white/[0.1] bg-[#0b1016] shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-white/[0.08] px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-cyan-500/25 bg-cyan-500/10 text-cyan-300">
              <BookOpen className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Testing Guide</h2>
              <p className="text-xs text-slate-400">
                Select any of the 5 test scenarios below to inspect records, steps, and expected results.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-white/[0.08] hover:text-white"
            aria-label="Close testing guide"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* All 5 Horizontal Scenario Tabs — Always Visible Simultaneously (no clipping/overflow) */}
        {guide && guide.available && guide.scenarios.length > 0 && (
          <div className="border-b border-white/[0.08] bg-[#0e141c] px-4 py-3 sm:px-6">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
              {guide.scenarios.map((sc) => {
                const selected = activeScenario?.id === sc.id;
                const scAccent = SCENARIO_ACCENTS[sc.id] || SCENARIO_ACCENTS["TC-01"];
                return (
                  <button
                    key={sc.id}
                    type="button"
                    onClick={() => setActiveId(sc.id)}
                    className={cn(
                      "flex flex-col items-start rounded-xl border px-3.5 py-2.5 text-left transition-all duration-200",
                      selected
                        ? scAccent.tabActive
                        : "border-white/[0.08] bg-[#131a23] text-slate-400 hover:border-white/[0.16] hover:bg-[#17202b] hover:text-slate-200"
                    )}
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          "h-2 w-2 rounded-full transition-opacity",
                          scAccent.dot,
                          selected ? "opacity-100" : "opacity-45"
                        )}
                      />
                      <span className="font-mono text-[11px] font-bold tracking-wide">
                        {sc.id}
                      </span>
                    </div>
                    <span className="mt-1 truncate w-full text-xs font-medium">
                      {scAccent.shortTitle || sc.title}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Active Scenario Content Pane (smooth fade transition on switch) */}
        <div className="flex-1 overflow-y-auto px-5 py-5 sm:px-6">
          {loading ? (
            <Spinner label="Loading testing guide..." />
          ) : error ? (
            <ErrorBanner message={error} />
          ) : !guide || !guide.available ? (
            <p className="text-sm text-slate-400">Testing guide file not found.</p>
          ) : (
            <div className="space-y-5">
              {activeScenario && (
                <div
                  key={activeScenario.id}
                  style={{ animation: "tgFadeIn 220ms ease-out" }}
                  className="space-y-4"
                >
                  {/* Scenario Title Banner */}
                  <div className={cn("rounded-xl border p-4 sm:p-5 space-y-2", accent.banner)}>
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span
                        className={cn(
                          "rounded-md px-2 py-0.5 font-mono text-xs font-bold ring-1 ring-inset",
                          accent.badge
                        )}
                      >
                        {activeScenario.id}
                      </span>
                      <h3 className="text-lg font-bold text-white">{activeScenario.title}</h3>
                    </div>
                    {activeScenario.overview && (
                      <StructuredMarkdown content={activeScenario.overview} />
                    )}
                  </div>

                  {/* Row 1: Customer Account + Preconditions */}
                  <div className="grid gap-4 lg:grid-cols-2">
                    <InfoCard
                      title="Customer Demo Account"
                      content={activeScenario.customer_info}
                      headingClass={accent.heading}
                    />
                    <InfoCard
                      title="Preconditions"
                      content={activeScenario.preconditions}
                      headingClass="text-slate-300"
                    />
                  </div>

                  {/* Row 2: Relevant Financial Records (full width for clean tables) */}
                  <InfoCard
                    title="Relevant Financial Records"
                    content={activeScenario.evidence}
                    headingClass={accent.heading}
                  />

                  {/* Row 3: Customer Steps & Admin Steps side-by-side */}
                  <div className="grid gap-4 lg:grid-cols-2">
                    <InfoCard
                      title="Customer Steps"
                      content={activeScenario.customer_actions}
                      headingClass="text-cyan-300"
                    />
                    <InfoCard
                      title="Admin Steps & Decision"
                      content={activeScenario.admin_actions}
                      headingClass="text-violet-300"
                    />
                  </div>

                  {/* Row 4: Expected AI Analysis & Customer Follow-Up */}
                  <div className="grid gap-4 lg:grid-cols-2">
                    <InfoCard
                      title="Expected AI Analysis"
                      content={activeScenario.ai_expected}
                      headingClass="text-teal-300"
                    />
                    <InfoCard
                      title="Customer Follow-Up"
                      content={activeScenario.customer_followup}
                      headingClass="text-sky-300"
                    />
                  </div>

                  {/* Row 5: Expected Final Status/Audit & Pass/Fail Checklist */}
                  <div className="grid gap-4 lg:grid-cols-2">
                    <InfoCard
                      title="Expected Final Status & Audit"
                      content={`${activeScenario.expected_status}\n\n${activeScenario.audit_notifications}`.trim()}
                      headingClass="text-amber-300"
                    />
                    <InfoCard
                      title="Pass / Fail Checklist"
                      content={activeScenario.checklist}
                      headingClass="text-emerald-300"
                    />
                  </div>
                </div>
              )}

              {/* Collapsible Case Status Mapping */}
              {guide.status_mapping.length > 0 && (
                <div className="rounded-xl border border-white/[0.08] bg-[#121821] overflow-hidden">
                  <button
                    type="button"
                    onClick={() => setShowStatusMap((v) => !v)}
                    className="flex w-full items-center justify-between px-5 py-3 text-left text-xs font-medium text-slate-300 transition hover:bg-white/[0.04]"
                  >
                    <span>Case Status Reference (Admin Internal vs. Customer-Facing Labels)</span>
                    {showStatusMap ? (
                      <ChevronDown className="h-4 w-4 text-slate-400" />
                    ) : (
                      <ChevronRight className="h-4 w-4 text-slate-400" />
                    )}
                  </button>
                  {showStatusMap && (
                    <div className="border-t border-white/[0.08] overflow-x-auto px-2 py-2">
                      <table className="w-full border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-white/[0.08] text-[11px] uppercase tracking-wide text-slate-400">
                            <th className="px-3 py-2 font-medium">Internal Status</th>
                            <th className="px-3 py-2 font-medium">Customer Label</th>
                            <th className="px-3 py-2 font-medium">Messaging</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-white/[0.06]">
                          {guide.status_mapping.map((row, idx) => (
                            <tr key={idx}>
                              <td className="px-3 py-2">{renderInline(`\`${row.internal}\``)}</td>
                              <td className="px-3 py-2 font-medium text-slate-100">{row.customer}</td>
                              <td className="px-3 py-2 text-slate-400">{row.messaging}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}

              {/* Separate Admin Demo Credentials Section — Always at the very bottom after all 5 scenarios */}
              {adminCreds && (
                <div className="rounded-xl border border-violet-500/25 bg-violet-500/[0.05] p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Shield className="h-4 w-4 text-violet-300" />
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-violet-200">
                        Admin Demo Credentials
                      </h4>
                    </div>
                    <span className="text-[11px] text-slate-400">
                      Open in a separate incognito / private browser window
                    </span>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2 text-xs">
                    <div className="flex items-center justify-between gap-2 rounded-lg border border-white/[0.08] bg-[#0e141c] px-4 py-2.5">
                      <div className="min-w-0">
                        <div className="text-[10px] uppercase tracking-wider text-slate-500">
                          Email
                        </div>
                        <div className="truncate font-mono text-cyan-300">{adminCreds.email}</div>
                      </div>
                      <CopyButton value={adminCreds.email} label="Copy" />
                    </div>
                    <div className="flex items-center justify-between gap-2 rounded-lg border border-white/[0.08] bg-[#0e141c] px-4 py-2.5">
                      <div className="min-w-0">
                        <div className="text-[10px] uppercase tracking-wider text-slate-500">
                          Password
                        </div>
                        <div className="truncate font-mono text-slate-100">
                          {adminCreds.password || "Not configured in .env"}
                        </div>
                      </div>
                      {adminCreds.password && <CopyButton value={adminCreds.password} label="Copy" />}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
