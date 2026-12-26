import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Bell,
  BookOpen,
  Bot,
  FilePlus2,
  Landmark,
  Wallet,
  X,
} from "lucide-react";
import { TestingGuideModal } from "../../components/DemoAccessModals";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { useAuth } from "../../contexts/AuthContext";
import { formatDateTime, formatRelativeTime } from "../../lib/utils";
import { api } from "../../services/api";
import type {
  CaseListItem,
  CustomerFinanceOverview,
  NotificationItem,
  Transaction,
} from "../../types";

export function CustomerHomePage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [finance, setFinance] = useState<CustomerFinanceOverview | null>(null);
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [selectedTx, setSelectedTx] = useState<Transaction | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showTestingGuide, setShowTestingGuide] = useState(false);

  useEffect(() => {
    Promise.all([
      api.getMyFinance().catch(() => null),
      api.listCases(),
      api.listNotifications(),
    ])
      .then(([fin, cs, nt]) => {
        setFinance(fin);
        setCases(cs);
        setNotifications(nt);
      })
      .catch((err) => setError((err as Error).message || "Failed to load dashboard."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading your financial dashboard..." />;

  const primaryAcc = finance?.accounts?.[0] || null;
  const activeCases = cases.filter((c) => !["resolved", "closed"].includes(c.status));

  return (
    <div className="space-y-6">
      <Card className="p-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <p className="text-[11px] font-semibold uppercase tracking-widest text-cyan-400">
              Financial Customer Portal
            </p>
            <h1 className="text-2xl font-bold text-white">Welcome, {user?.full_name}</h1>
            <p className="text-sm text-slate-400">
              Review your account summary, recent transactions, and track support cases clearly.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Button onClick={() => navigate("/cases/new")}>
              <FilePlus2 className="h-4 w-4" />
              Raise Support Case
            </Button>
            <Button variant="secondary" onClick={() => navigate("/assistant")}>
              <Bot className="h-4 w-4 text-cyan-400" />
              AI Assistant
            </Button>
          </div>
        </div>
      </Card>

      {error && <ErrorBanner message={error} />}

      {/* Account Summary & Balance */}
      {primaryAcc && (
        <div className="grid gap-4 sm:grid-cols-3">
          <Card className="p-5">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Available Balance</span>
              <Wallet className="h-4 w-4 text-cyan-400" />
            </div>
            <div className="mt-2 font-mono text-2xl font-bold text-white">
              {primaryAcc.currency} {primaryAcc.available_balance.toLocaleString()}
            </div>
            <div className="mt-1 text-xs text-slate-500">{primaryAcc.account_number}</div>
          </Card>
          <Card className="p-5">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Account Type</span>
              <Landmark className="h-4 w-4 text-violet-300" />
            </div>
            <div className="mt-2 text-xl font-semibold text-white">{primaryAcc.account_type}</div>
            <div className="mt-1 text-xs text-slate-400">
              Ledger: {primaryAcc.currency} {primaryAcc.ledger_balance.toLocaleString()}
            </div>
          </Card>
          <Card className="p-5">
            <div className="text-xs text-slate-400">Active Support Cases</div>
            <div className="mt-2 font-mono text-2xl font-bold text-white">{activeCases.length}</div>
            <div className="mt-1 text-xs text-slate-400">{cases.length} total submitted</div>
          </Card>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Recent Transactions */}
        <Card className="lg:col-span-2 overflow-hidden">
          <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
            <h2 className="text-sm font-semibold text-white">Recent Transactions</h2>
            <span className="text-xs text-slate-500">Click row for details</span>
          </div>
          {!finance?.transactions.length ? (
            <p className="px-5 py-8 text-center text-sm text-slate-400">No transactions on this account yet.</p>
          ) : (
            <div className="max-h-[320px] overflow-auto">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-[#0c1116] text-slate-400">
                  <tr>
                    <th className="px-5 py-2.5">Date</th>
                    <th className="px-4 py-2.5">Type / Merchant</th>
                    <th className="px-4 py-2.5">Amount</th>
                    <th className="px-5 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06]">
                  {finance.transactions.slice(0, 12).map((tx) => (
                    <tr
                      key={tx.transaction_id}
                      onClick={() => setSelectedTx(tx)}
                      className="cursor-pointer hover:bg-white/[0.04]"
                    >
                      <td className="px-5 py-3 whitespace-nowrap text-slate-400">{formatDateTime(tx.created_at)}</td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-100">{tx.transaction_type}</div>
                        <div className="text-[11px] text-slate-400">{tx.merchant_or_beneficiary || tx.description}</div>
                      </td>
                      <td className={`px-4 py-3 font-mono font-semibold whitespace-nowrap ${tx.direction === "credit" ? "text-cyan-300" : "text-white"}`}>
                        {tx.direction === "credit" ? "+" : "-"}{tx.currency} {tx.amount.toLocaleString()}
                      </td>
                      <td className="px-5 py-3 whitespace-nowrap"><StatusBadge status={tx.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        {/* Latest Important Notifications */}
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Bell className="h-4 w-4 text-cyan-400" />
              Notifications
            </div>
            <Link to="/notifications" className="text-xs font-medium text-cyan-400 hover:text-cyan-300">All →</Link>
          </div>
          <div className="max-h-[320px] divide-y divide-white/[0.06] overflow-y-auto">
            {notifications.filter((n) => !n.is_read).length === 0 ? (
              <p className="px-5 py-8 text-center text-sm text-slate-400">
                No unread notifications. View past updates in Notifications → History.
              </p>
            ) : (
              notifications
                .filter((n) => !n.is_read)
                .slice(0, 6)
                .map((n) => (
                  <button
                    key={n.notification_id}
                    type="button"
                    onClick={async () => {
                      setNotifications((prev) =>
                        prev.map((row) =>
                          row.notification_id === n.notification_id
                            ? { ...row, is_read: true }
                            : row
                        )
                      );
                      window.dispatchEvent(new Event("eas:notifications-changed"));
                      try {
                        await api.markNotificationRead(n.notification_id);
                        window.dispatchEvent(new Event("eas:notifications-changed"));
                      } catch {
                        // ignore transient error
                      }
                      if (n.case_id) navigate(`/cases/${n.case_id}`);
                    }}
                    className="block w-full px-5 py-3.5 text-left text-xs space-y-1 transition hover:bg-white/[0.04]"
                  >
                    <div className="flex items-center gap-2 font-semibold text-slate-100">
                      <span className="h-1.5 w-1.5 rounded-full bg-cyan-400" />
                      <span className="truncate">{n.title}</span>
                    </div>
                    <p className="text-slate-400 line-clamp-2">{n.message}</p>
                    <div className="text-[10px] text-slate-500">{formatRelativeTime(n.created_at)}</div>
                  </button>
                ))
            )}
          </div>
        </Card>
      </div>

      {/* Active Support Cases */}
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
          <h2 className="text-sm font-semibold text-white">My Support Cases</h2>
          <Link to="/cases" className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300">
            View all <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
        {cases.length === 0 ? (
          <p className="px-5 py-8 text-center text-sm text-slate-400">You have not raised any support cases yet.</p>
        ) : (
          <div className="divide-y divide-white/[0.06]">
            {cases.slice(0, 5).map((cs) => (
              <Link key={cs.case_id} to={`/cases/${cs.case_id}`} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 hover:bg-white/[0.03]">
                <div className="min-w-0 space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-cyan-400">{cs.case_id}</span>
                    <StatusBadge status={cs.status} customerFacing />
                  </div>
                  <div className="truncate text-sm font-medium text-white">{cs.title}</div>
                </div>
                <span className="text-xs font-medium text-cyan-400">View Case →</span>
              </Link>
            ))}
          </div>
        )}
      </Card>

      {/* Transaction Detail Modal */}
      {selectedTx && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-md p-6 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-base font-bold text-white">Transaction Details</h2>
                <p className="font-mono text-xs text-cyan-400">{selectedTx.transaction_id}</p>
              </div>
              <button onClick={() => setSelectedTx(null)} className="rounded-lg p-1 text-slate-400 hover:bg-white/[0.08]">
                <X className="h-4 w-4" />
              </button>
            </div>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div><dt className="text-slate-400">Amount</dt><dd className="mt-0.5 font-mono text-sm font-bold text-white">{selectedTx.currency} {selectedTx.amount.toLocaleString()}</dd></div>
              <div><dt className="text-slate-400">Status</dt><dd className="mt-0.5"><StatusBadge status={selectedTx.status} /></dd></div>
              <div><dt className="text-slate-400">Type</dt><dd className="mt-0.5 text-slate-200">{selectedTx.transaction_type}</dd></div>
              <div><dt className="text-slate-400">Date</dt><dd className="mt-0.5 text-slate-200">{formatDateTime(selectedTx.created_at)}</dd></div>
              <div className="col-span-2"><dt className="text-slate-400">Reference ID</dt><dd className="mt-0.5 font-mono text-cyan-300">{selectedTx.reference_id || "—"}</dd></div>
              {selectedTx.merchant_or_beneficiary && <div className="col-span-2"><dt className="text-slate-400">Merchant / Beneficiary</dt><dd className="mt-0.5 text-slate-200">{selectedTx.merchant_or_beneficiary}</dd></div>}
            </dl>
            <div className="flex items-center justify-between pt-3 border-t border-white/[0.08]">
              <Link to={`/cases/new?tx=${encodeURIComponent(selectedTx.transaction_id)}`} className="text-xs font-medium text-cyan-400 hover:underline">
                Report issue with this transaction
              </Link>
              <Button size="sm" variant="secondary" onClick={() => setSelectedTx(null)}>Close</Button>
            </div>
          </Card>
        </div>
      )}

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
