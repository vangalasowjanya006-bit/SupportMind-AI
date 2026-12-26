import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Bot, FilePlus2, FileText, Search } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, EmptyState, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { formatDateTime } from "../../lib/utils";
import { api } from "../../services/api";
import type { CaseListItem } from "../../types";

const FINANCIAL_CATEGORY_OPTIONS = [
  "Transaction Issues",
  "Payments & Transfers",
  "Refunds",
  "Cards & UPI",
  "Loans & EMI",
  "Fraud & Security",
  "Account Balance",
  "Account & Authentication",
  "General Financial Support",
];

const CUSTOMER_STATUS_OPTIONS = [
  { value: "open", label: "Submitted" },
  { value: "under_review", label: "Under Review" },
  { value: "waiting_for_customer", label: "Waiting for Your Response" },
  { value: "in_progress", label: "In Progress" },
  { value: "escalated", label: "Escalated" },
  { value: "resolved", label: "Resolved" },
  { value: "closed", label: "Closed" },
];

export function MyCasesPage() {
  const navigate = useNavigate();
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    const apiStatus =
      statusFilter && statusFilter !== "under_review" ? statusFilter : undefined;
    api
      .listCases({
        status: apiStatus,
        category: categoryFilter || undefined,
        search: search.trim() || undefined,
      })
      .then((rows) => {
        if (statusFilter === "under_review") {
          setCases(
            rows.filter((r) =>
              ["under_review", "awaiting_approval"].includes(r.status.toLowerCase())
            )
          );
        } else {
          setCases(rows);
        }
      })
      .catch((err) => setError(err.message || "Failed to load cases."))
      .finally(() => setLoading(false));
  }, [statusFilter, categoryFilter, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">My Support Cases</h1>
          <p className="text-xs text-slate-400">
            Track status, assigned support agents, and full conversation history for your tickets.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Button variant="secondary" onClick={() => navigate("/assistant")}>
            <Bot className="h-4 w-4 text-teal-400" />
            Start Assistant
          </Button>
          <Button onClick={() => navigate("/cases/new")}>
            <FilePlus2 className="h-4 w-4" />
            Create Case
          </Button>
        </div>
      </div>

      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-[1fr_190px_190px]">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by case ID, title, or category..."
              className="w-full rounded-lg border py-2 pl-9 pr-3 text-sm"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
            className="rounded-lg border px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            {CUSTOMER_STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            aria-label="Filter by category"
            className="rounded-lg border px-3 py-2 text-sm"
          >
            <option value="">All Categories</option>
            {FINANCIAL_CATEGORY_OPTIONS.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>
      </Card>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card>
          <Spinner label="Loading support cases..." />
        </Card>
      ) : cases.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-5 w-5" />}
          title="No support cases found"
          description="You don't have any matching support cases yet. Create a new case to reach our support team."
          action={
            <Button size="sm" onClick={() => navigate("/cases/new")}>
              <FilePlus2 className="h-3.5 w-3.5" />
              Create Support Case
            </Button>
          }
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/[0.08] bg-[#0f1419] text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-5 py-3.5">Case ID</th>
                  <th className="px-5 py-3.5">Title</th>
                  <th className="px-5 py-3.5">Category</th>
                  <th className="px-5 py-3.5">Priority</th>
                  <th className="px-5 py-3.5">Assigned</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5">Updated</th>
                  <th className="px-5 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {cases.map((item) => (
                  <tr key={item.case_id} className="transition hover:bg-white/[0.03]">
                    <td className="px-5 py-4 font-mono font-medium text-teal-400 whitespace-nowrap">
                      {item.case_id}
                    </td>
                    <td className="max-w-xs px-5 py-4">
                      <div className="truncate font-medium text-slate-100">{item.title}</div>
                      <div className="truncate text-[11px] text-slate-500">
                        Created {formatDateTime(item.created_at)}
                      </div>
                    </td>
                    <td className="px-5 py-4 text-slate-300 whitespace-nowrap">
                      {item.issue_category}
                    </td>
                    <td className="px-5 py-4">
                      <StatusBadge status={item.priority} />
                    </td>
                    <td className="px-5 py-4 text-slate-400 whitespace-nowrap">
                      {item.assigned_agent_name || "Unassigned"}
                    </td>
                    <td className="px-5 py-4">
                      <StatusBadge status={item.status} customerFacing />
                    </td>
                    <td className="px-5 py-4 text-slate-400 whitespace-nowrap">
                      {formatDateTime(item.updated_at || item.created_at)}
                    </td>
                    <td className="px-5 py-4 text-right whitespace-nowrap">
                      <Link
                        to={`/cases/${item.case_id}`}
                        className="inline-flex items-center gap-1 font-semibold text-teal-400 hover:text-teal-300"
                      >
                        Open
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
