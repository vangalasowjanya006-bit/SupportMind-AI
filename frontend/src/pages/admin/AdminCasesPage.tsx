import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, Inbox, Search } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import {
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Pagination,
  Spinner,
} from "../../components/ui/Primitives";
import { cn, formatDateTime } from "../../lib/utils";
import { api } from "../../services/api";
import type { CaseListItem } from "../../types";

const PAGE_SIZE = 15;

const STATUS_TABS = [
  { key: "", label: "All Cases" },
  { key: "open", label: "New" },
  { key: "under_review", label: "Under Review" },
  { key: "awaiting_approval", label: "Pending Admin Decision" },
  { key: "waiting_for_customer", label: "Waiting for Customer" },
  { key: "in_progress", label: "In Progress" },
  { key: "escalated", label: "Escalated" },
  { key: "resolved", label: "Resolved" },
  { key: "closed", label: "Closed" },
];

export function AdminCasesPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState(searchParams.get("status") || "");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .listCases({
        status: statusFilter || undefined,
        search: search.trim() || undefined,
      })
      .then(setCases)
      .catch((err) => setError((err as Error).message || "Failed to load cases."))
      .finally(() => setLoading(false));
  }, [statusFilter, search]);

  useEffect(() => {
    setPage(1);
  }, [statusFilter, search]);

  const totalPages = Math.max(1, Math.ceil(cases.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageRows = useMemo(
    () => cases.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE),
    [cases, safePage]
  );

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Operations"
        title="Support Inbox"
        description="Click any case row to review verified financial evidence, AI analysis, and make your final admin decision."
      />

      <Card className="p-4 space-y-3">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by case ID, customer name/ID, category, or subject..."
            className="w-full rounded-lg border py-2.5 pl-10 pr-4 text-sm"
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {STATUS_TABS.map((t) => (
            <button
              key={t.key}
              onClick={() => setStatusFilter(t.key)}
              className={cn(
                "rounded-lg px-3 py-1.5 text-xs font-medium transition whitespace-nowrap",
                statusFilter === t.key
                  ? "bg-cyan-600 text-white"
                  : "border border-white/[0.08] bg-[#151c24] text-slate-400 hover:text-white"
              )}
            >
              {t.label}
            </button>
          ))}
        </div>
      </Card>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card><Spinner label="Loading support inbox..." /></Card>
      ) : cases.length === 0 ? (
        <EmptyState
          icon={<Inbox className="h-6 w-6" />}
          title="No cases match this view"
          description="Try another status filter or clear your search query."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="max-h-[calc(100vh-300px)] overflow-auto">
            <table className="w-full min-w-[920px] text-left text-sm">
              <thead className="sticky top-0 z-10 border-b border-white/[0.08] bg-[#0c1116] text-xs font-semibold uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-5 py-3.5">Case ID</th>
                  <th className="px-4 py-3.5">Customer</th>
                  <th className="px-4 py-3.5">Subject</th>
                  <th className="px-4 py-3.5">Category</th>
                  <th className="px-4 py-3.5">Priority</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5">Created</th>
                  <th className="px-5 py-3.5 text-right">Open</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {pageRows.map((c) => (
                  <tr
                    key={c.case_id}
                    onClick={() => navigate(`/admin/cases/${c.case_id}`)}
                    className="cursor-pointer transition hover:bg-white/[0.04]"
                  >
                    <td className="px-5 py-3.5 font-mono text-xs font-semibold text-cyan-400 whitespace-nowrap">
                      {c.case_id}
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <div className="font-medium text-white">{c.customer_name || c.customer_id}</div>
                      <div className="font-mono text-xs text-slate-500">{c.customer_id}</div>
                    </td>
                    <td className="max-w-sm px-4 py-3.5">
                      <div className="truncate font-medium text-slate-100">{c.title}</div>
                      {c.issue_type && <div className="text-xs text-slate-400">{c.issue_type}</div>}
                    </td>
                    <td className="px-4 py-3.5 text-slate-300 whitespace-nowrap">{c.issue_category}</td>
                    <td className="px-4 py-3.5 whitespace-nowrap"><StatusBadge status={c.priority} /></td>
                    <td className="px-4 py-3.5 whitespace-nowrap"><StatusBadge status={c.status} /></td>
                    <td className="px-4 py-3.5 text-xs text-slate-400 whitespace-nowrap">{formatDateTime(c.created_at)}</td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      <ArrowRight className="ml-auto h-4 w-4 text-cyan-400" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={safePage} totalPages={totalPages} totalItems={cases.length} pageSize={PAGE_SIZE} onPageChange={setPage} />
        </Card>
      )}
    </div>
  );
}
