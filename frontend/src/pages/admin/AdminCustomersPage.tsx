import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Eye,
  FileText,
  History,
  MessageSquare,
  Search,
  Sparkles,
  User as UserIcon,
  Users,
} from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import {
  Button,
  Card,
  Drawer,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Pagination,
  Spinner,
} from "../../components/ui/Primitives";
import { cn, formatDateTime, humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type {
  AuditHistoryItem,
  CaseListItem,
  Customer,
  CustomerFinanceOverview,
} from "../../types";

const PAGE_SIZE = 12;

type DrawerTab = "overview" | "transactions" | "loans" | "cases" | "audit";

export function AdminCustomersPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [allCases, setAllCases] = useState<CaseListItem[]>([]);
  const [auditEvents, setAuditEvents] = useState<AuditHistoryItem[]>([]);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [page, setPage] = useState(1);

  const [selected, setSelected] = useState<CustomerFinanceOverview | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerTab, setDrawerTab] = useState<DrawerTab>("overview");
  const [drawerLoading, setDrawerLoading] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      api.listCustomers(),
      api.listCases(),
      api.listAuditEvents({ page: 1, page_size: 100 }).catch(() => ({ items: [] as AuditHistoryItem[] })),
    ])
      .then(([custRows, caseRows, audPage]) => {
        setCustomers(custRows);
        setAllCases(caseRows);
        setAuditEvents(audPage.items || []);
      })
      .catch((err) => setError((err as Error).message || "Failed to load customers."))
      .finally(() => setLoading(false));
  }, []);

  const caseCountMap = useMemo(() => {
    const m = new Map<string, number>();
    for (const c of allCases) {
      m.set(c.customer_id, (m.get(c.customer_id) || 0) + 1);
    }
    return m;
  }, [allCases]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return customers.filter((c) => {
      if (statusFilter && c.status.toLowerCase() !== statusFilter.toLowerCase()) return false;
      if (sourceFilter && (c.data_source || "real") !== sourceFilter) return false;
      if (q) {
        const hay = `${c.name} ${c.email || ""} ${c.customer_id} ${c.plan}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [customers, search, statusFilter, sourceFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageRows = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  useEffect(() => {
    setPage(1);
  }, [search, statusFilter, sourceFilter]);

  const openCustomer = async (cust: Customer) => {
    setDrawerOpen(true);
    setDrawerTab("overview");
    setDrawerLoading(true);
    setError(null);
    try {
      setSelected(await api.getCustomerFinance(cust.customer_id));
    } catch (err) {
      setError((err as Error).message || "Failed to load customer details.");
      setSelected(null);
    } finally {
      setDrawerLoading(false);
    }
  };

  const selectedCust = selected?.customer || null;
  const customerCases = selectedCust
    ? allCases.filter((c) => c.customer_id === selectedCust.customer_id)
    : [];
  const customerCaseIds = new Set(customerCases.map((c) => c.case_id));
  const customerAudit = selectedCust
    ? auditEvents.filter(
        (ev) =>
          (ev.case_id && customerCaseIds.has(ev.case_id)) ||
          (selectedCust.email && ev.actor === selectedCust.email)
      )
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Directory"
        title="Customers"
        description={`Browse and inspect all ${customers.length} customer records — real registered accounts and clearly labelled synthetic demo profiles.`}
      />

      {/* Spacious Filter Toolbar */}
      <Card className="p-5">
        <div className="grid gap-4 md:grid-cols-[1fr_190px_190px]">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by customer name, email, ID, or plan..."
              className="w-full rounded-lg border py-2.5 pl-10 pr-4 text-sm"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by account status"
            className="rounded-lg border px-3.5 py-2.5 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
            <option value="suspended">Suspended</option>
          </select>

          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            aria-label="Filter by data source"
            className="rounded-lg border px-3.5 py-2.5 text-sm"
          >
            <option value="">All Sources ({customers.length})</option>
            <option value="real">Real Accounts</option>
            <option value="synthetic">Synthetic Demo</option>
          </select>
        </div>

        {(search || statusFilter || sourceFilter) && (
          <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
            <span>
              Matching <strong className="text-white">{filtered.length}</strong> of{" "}
              {customers.length} customers
            </span>
            <button
              onClick={() => {
                setSearch("");
                setStatusFilter("");
                setSourceFilter("");
              }}
              className="font-medium text-teal-400 hover:text-teal-300"
            >
              Clear filters
            </button>
          </div>
        )}
      </Card>

      {error && <ErrorBanner message={error} />}

      {/* Wide Paginated Customer Table */}
      {loading ? (
        <Card>
          <Spinner label="Loading customer directory..." />
        </Card>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<Users className="h-6 w-6" />}
          title="No customers match your filters"
          description="Try broadening your search query or clearing active status/source filters."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="max-h-[calc(100vh-310px)] overflow-auto">
            <table className="w-full min-w-[920px] text-left text-sm">
              <thead className="sticky top-0 z-10 border-b border-white/[0.08] bg-[#0c1116] text-xs font-semibold uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-6 py-4">Customer</th>
                  <th className="px-5 py-4">Customer ID</th>
                  <th className="px-5 py-4">Plan</th>
                  <th className="px-5 py-4">Status</th>
                  <th className="px-5 py-4">Source</th>
                  <th className="px-5 py-4 text-center">Cases</th>
                  <th className="px-5 py-4">Registered</th>
                  <th className="px-6 py-4 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {pageRows.map((c) => (
                  <tr
                    key={c.customer_id}
                    onClick={() => void openCustomer(c)}
                    className="cursor-pointer transition hover:bg-white/[0.03]"
                  >
                    <td className="px-6 py-4">
                      <div className="font-semibold text-white">{c.name}</div>
                      <div className="mt-0.5 text-xs text-slate-400">
                        {c.email || "No email provided"}
                      </div>
                    </td>
                    <td className="px-5 py-3.5 font-mono text-xs text-cyan-400 whitespace-nowrap">
                      {c.customer_id}
                    </td>
                    <td className="px-5 py-4 text-slate-300 whitespace-nowrap">{c.plan}</td>
                    <td className="px-5 py-4 whitespace-nowrap">
                      <StatusBadge status={c.status} />
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap">
                      {c.data_source === "synthetic" ? (
                        <span className="rounded-md border border-violet-500/30 bg-violet-500/15 px-2 py-0.5 text-xs font-medium text-violet-200">
                          Synthetic
                        </span>
                      ) : (
                        <span className="rounded-md border border-cyan-500/30 bg-cyan-500/15 px-2 py-0.5 text-xs font-medium text-cyan-200">
                          Real
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-4 text-center font-mono font-semibold text-white">
                      {caseCountMap.get(c.customer_id) || 0}
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-400 whitespace-nowrap">
                      {formatDateTime(c.created_at)}
                    </td>
                    <td className="px-6 py-4 text-right whitespace-nowrap">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={(e) => {
                          e.stopPropagation();
                          void openCustomer(c);
                        }}
                      >
                        <Eye className="h-3.5 w-3.5" />
                        View
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <Pagination
            page={safePage}
            totalPages={totalPages}
            totalItems={filtered.length}
            pageSize={PAGE_SIZE}
            onPageChange={setPage}
          />
        </Card>
      )}

      {/* Spacious Slide-Over Customer Detail Drawer */}
      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={selectedCust?.name || "Customer Details"}
        subtitle={
          selectedCust ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-cyan-300">{selectedCust.customer_id}</span>
              <span>·</span>
              <span>{selectedCust.email || "No email"}</span>
              <StatusBadge status={selectedCust.status} />
            </div>
          ) : undefined
        }
      >
        {drawerLoading || !selected || !selectedCust ? (
          <Spinner label="Loading customer financial profile..." />
        ) : (
          <div className="space-y-5">
            <div className="flex flex-wrap gap-1.5 rounded-xl border border-white/[0.08] bg-[#151c24] p-1.5">
              {(
                [
                  { id: "overview", label: "Overview", icon: UserIcon },
                  { id: "transactions", label: `Txns (${selected.transactions.length})`, icon: Sparkles },
                  { id: "loans", label: `Loans (${selected.loans.length})`, icon: MessageSquare },
                  { id: "cases", label: `Cases (${customerCases.length})`, icon: FileText },
                  { id: "audit", label: `Audit (${customerAudit.length})`, icon: History },
                ] as const
              ).map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  onClick={() => setDrawerTab(id)}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium transition",
                    drawerTab === id
                      ? "bg-cyan-600 text-white"
                      : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </div>

            {drawerTab === "overview" && (
              <div className="space-y-4">
                {selected.accounts.map((acc) => (
                  <Card key={acc.account_id} className="p-4 grid gap-3 sm:grid-cols-3 text-xs">
                    <div>
                      <div className="text-slate-400">{acc.account_type} Account</div>
                      <div className="mt-1 font-mono text-cyan-300">{acc.account_number}</div>
                    </div>
                    <div>
                      <div className="text-slate-400">Available Balance</div>
                      <div className="mt-1 font-mono text-base font-bold text-white">
                        {acc.currency} {acc.available_balance.toLocaleString()}
                      </div>
                    </div>
                    <div>
                      <div className="text-slate-400">Ledger Balance</div>
                      <div className="mt-1 font-mono text-base font-semibold text-slate-200">
                        {acc.currency} {acc.ledger_balance.toLocaleString()}
                      </div>
                    </div>
                  </Card>
                ))}

                <Card className="p-5">
                  <h3 className="mb-3 text-sm font-semibold text-white">Profile &amp; KYC</h3>
                  <dl className="grid gap-3 sm:grid-cols-2 text-xs">
                    <div><dt className="text-slate-400">Full Name</dt><dd className="mt-0.5 text-white font-medium">{selectedCust.name}</dd></div>
                    <div><dt className="text-slate-400">Email</dt><dd className="mt-0.5 text-slate-200">{selectedCust.email || "—"}</dd></div>
                    <div><dt className="text-slate-400">Phone</dt><dd className="mt-0.5 text-slate-200">{selectedCust.phone || "—"}</dd></div>
                    <div><dt className="text-slate-400">Segment</dt><dd className="mt-0.5 text-slate-200">{selectedCust.customer_segment || selectedCust.plan}</dd></div>
                    <div><dt className="text-slate-400">KYC Status</dt><dd className="mt-0.5"><StatusBadge status={selectedCust.kyc_status || "verified"} /></dd></div>
                    <div><dt className="text-slate-400">Support Cases</dt><dd className="mt-0.5 font-mono text-white">{customerCases.length}</dd></div>
                  </dl>
                </Card>
              </div>
            )}

            {drawerTab === "transactions" && (
              <div className="space-y-2.5">
                {selected.transactions.length === 0 ? (
                  <p className="py-8 text-center text-sm text-slate-400">No transactions recorded.</p>
                ) : (
                  <div className="overflow-x-auto rounded-xl border border-white/[0.08]">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-[#151c24] text-slate-400">
                        <tr>
                          <th className="px-3 py-2.5">TX ID / Ref</th>
                          <th className="px-3 py-2.5">Type</th>
                          <th className="px-3 py-2.5">Amount</th>
                          <th className="px-3 py-2.5">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/[0.06]">
                        {selected.transactions.slice(0, 30).map((tx) => (
                          <tr key={tx.transaction_id}>
                            <td className="px-3 py-2.5 font-mono text-cyan-400">
                              <div>{tx.transaction_id}</div>
                              <div className="text-[10px] text-slate-500">{tx.reference_id}</div>
                            </td>
                            <td className="px-3 py-2.5 text-slate-200">
                              <div>{tx.transaction_type}</div>
                              <div className="text-[10px] text-slate-400 truncate max-w-[140px]">{tx.merchant_or_beneficiary || tx.description}</div>
                            </td>
                            <td className={`px-3 py-2.5 font-mono font-semibold ${tx.direction === "credit" ? "text-cyan-300" : "text-slate-100"}`}>
                              {tx.direction === "credit" ? "+" : "-"}{tx.currency} {tx.amount.toLocaleString()}
                            </td>
                            <td className="px-3 py-2.5"><StatusBadge status={tx.status} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}

            {drawerTab === "loans" && (
              <div className="space-y-3">
                {selected.loans.length === 0 ? (
                  <p className="py-8 text-center text-sm text-slate-400">No active loans for this customer.</p>
                ) : (
                  selected.loans.map((ln) => (
                    <Card key={ln.loan_id} className="p-4 space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-white">{ln.loan_type} ({ln.loan_id})</span>
                        <StatusBadge status={ln.status} />
                      </div>
                      <div className="grid grid-cols-3 gap-2 text-slate-300">
                        <div>Principal: <strong>₹{ln.principal_amount.toLocaleString()}</strong></div>
                        <div>Outstanding: <strong className="text-cyan-300">₹{ln.outstanding_amount.toLocaleString()}</strong></div>
                        <div>EMI: <strong>₹{ln.emi_amount.toLocaleString()}</strong></div>
                      </div>
                      <div className="text-[11px] text-slate-400">Rate: {ln.interest_rate}% · Next due: {ln.next_due_date}</div>
                    </Card>
                  ))
                )}
              </div>
            )}

            {drawerTab === "cases" && (
              <div className="space-y-3">
                {customerCases.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-white/[0.1] p-8 text-center text-sm text-slate-400">
                    No support cases submitted by this customer yet.
                  </p>
                ) : (
                  customerCases.map((cs) => (
                    <Link
                      key={cs.case_id}
                      to={`/admin/cases/${cs.case_id}`}
                      onClick={() => setDrawerOpen(false)}
                      className="block rounded-xl border border-white/[0.08] bg-[#161e24] p-4 transition hover:border-teal-500/40"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs text-teal-300">{cs.case_id}</span>
                          <StatusBadge status={cs.status} />
                          <StatusBadge status={cs.priority} />
                        </div>
                        <ArrowRight className="h-4 w-4 text-slate-400" />
                      </div>
                      <div className="mt-2 text-sm font-semibold text-white">{cs.title}</div>
                      <div className="mt-1 text-xs text-slate-400">
                        {cs.issue_category}
                        {cs.issue_type ? ` / ${cs.issue_type}` : ""} ·{" "}
                        {formatDateTime(cs.updated_at || cs.created_at)}
                      </div>
                    </Link>
                  ))
                )}
              </div>
            )}

            {drawerTab === "audit" && (
              <div className="space-y-2.5">
                {customerAudit.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-white/[0.1] p-8 text-center text-sm text-slate-400">
                    No recent audit entries matched this customer.
                  </p>
                ) : (
                  customerAudit.map((ev) => (
                    <div
                      key={ev.id}
                      className="rounded-lg border border-white/[0.08] bg-[#161e24] p-3.5 text-sm"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-medium text-white">{humanizeLabel(ev.event_type)}</span>
                        <span className="text-xs text-slate-400">{formatDateTime(ev.created_at)}</span>
                      </div>
                      <div className="mt-1 text-xs text-slate-400">
                        Actor: {ev.actor} {ev.case_id ? `· Case: ${ev.case_id}` : ""}
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}
