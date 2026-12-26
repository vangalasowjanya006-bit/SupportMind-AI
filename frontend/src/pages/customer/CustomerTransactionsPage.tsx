import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, CreditCard, Info, X } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, EmptyState, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { formatCurrency, formatDateTime, humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type { PaymentProviderStatus, RefundRequest, Transaction } from "../../types";

export function CustomerTransactionsPage() {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [refunds, setRefunds] = useState<RefundRequest[]>([]);
  const [paymentStatus, setPaymentStatus] = useState<PaymentProviderStatus | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [selected, setSelected] = useState<Transaction | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api.listTransactions(statusFilter ? { status: statusFilter } : undefined),
      api.listRefundRequests(),
      api.getPaymentStatus(),
    ])
      .then(([txs, rfs, pay]) => {
        setTransactions(txs);
        setRefunds(rfs);
        setPaymentStatus(pay);
      })
      .catch((err) => setError((err as Error).message || "Failed to load transactions."))
      .finally(() => setLoading(false));
  }, [statusFilter]);

  const refundByTx = new Map<string, RefundRequest>();
  refunds.forEach((r) => {
    if (r.transaction_id) refundByTx.set(r.transaction_id, r);
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-widest text-teal-400">
            Billing & Payments
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-white">My Transactions</h1>
          <p className="mt-1 text-xs text-slate-400">
            View payment records, transaction statuses, and linked refund requests for your account.
          </p>
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border px-3 py-2 text-xs"
          aria-label="Filter transactions by status"
        >
          <option value="">All Statuses</option>
          <option value="completed">Completed / Successful</option>
          <option value="pending">Pending</option>
          <option value="failed">Failed</option>
          <option value="refunded">Refunded</option>
          <option value="partially_refunded">Partially Refunded</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {paymentStatus && !paymentStatus.configured && (
        <div className="flex items-start gap-3 rounded-xl border border-[#d4af6a]/30 bg-[#d4af6a]/10 p-4 text-xs text-[#e5c78b]">
          <Info className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <div className="font-semibold">Payment Provider Not Configured</div>
            <p className="mt-0.5 text-[#e5c78b]/80">
              {paymentStatus.message} No live card charges or real bank transfers are processed.
            </p>
          </div>
        </div>
      )}

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card>
          <Spinner label="Loading transactions..." />
        </Card>
      ) : transactions.length === 0 ? (
        <EmptyState
          icon={<CreditCard className="h-5 w-5" />}
          title="No transactions recorded"
          description="There are no payment or billing transactions stored in PostgreSQL for your account yet."
          action={
            <Link to="/cases/new">
              <Button size="sm">Report a Billing Question</Button>
            </Link>
          }
        />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead>
              <tr className="border-b border-white/[0.06] text-[11px] uppercase tracking-wider text-slate-400">
                <th className="px-5 py-3.5 font-semibold">Transaction ID</th>
                <th className="px-5 py-3.5 font-semibold">Date</th>
                <th className="px-5 py-3.5 font-semibold">Amount</th>
                <th className="px-5 py-3.5 font-semibold">Method</th>
                <th className="px-5 py-3.5 font-semibold">Status</th>
                <th className="px-5 py-3.5 font-semibold">Refund Status</th>
                <th className="px-5 py-3.5 font-semibold text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06]">
              {transactions.map((tx) => {
                const rf = refundByTx.get(tx.transaction_id);
                return (
                  <tr key={tx.transaction_id} className="transition hover:bg-white/[0.02]">
                    <td className="px-5 py-3.5 font-mono text-teal-300">
                      {tx.transaction_id}
                      {tx.is_sandbox && (
                        <span className="ml-2 rounded border border-[#d4af6a]/30 bg-[#d4af6a]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#e5c78b]">
                          TEST/SANDBOX
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-slate-300">{formatDateTime(tx.created_at)}</td>
                    <td className="px-5 py-3.5 font-mono font-semibold text-white">
                      {formatCurrency(tx.amount)}
                    </td>
                    <td className="px-5 py-3.5 text-slate-400">
                      {tx.payment_method ? humanizeLabel(tx.payment_method) : "—"}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge status={tx.status} />
                    </td>
                    <td className="px-5 py-3.5">
                      {rf ? (
                        <StatusBadge status={rf.status} />
                      ) : tx.refunded_amount && tx.refunded_amount > 0 ? (
                        <span className="text-teal-300">
                          {formatCurrency(tx.refunded_amount)} refunded
                        </span>
                      ) : (
                        <span className="text-slate-500">None</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <Button size="sm" variant="ghost" onClick={() => setSelected(tx)}>
                        Inspect
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}

      {/* Refund requests section */}
      {refunds.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-100">My Refund Requests</h2>
          <Card className="divide-y divide-white/[0.06]">
            {refunds.map((rf) => (
              <div
                key={rf.refund_request_id}
                className="flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-semibold text-teal-300">
                      {rf.refund_request_id}
                    </span>
                    <StatusBadge status={rf.status} />
                    {rf.execution_mode === "simulated" && (
                      <span className="rounded bg-[#d4af6a]/15 px-1.5 py-0.5 text-[10px] text-[#e5c78b]">
                        Simulated
                      </span>
                    )}
                  </div>
                  <div className="text-slate-300">{rf.reason}</div>
                  {rf.review_notes && (
                    <div className="text-slate-400">Admin note: {rf.review_notes}</div>
                  )}
                </div>
                <div className="flex shrink-0 items-center gap-4 text-xs">
                  <span className="font-mono font-semibold text-white">
                    {formatCurrency(rf.amount)}
                  </span>
                  <Link
                    to={`/cases/${rf.case_id}`}
                    className="font-medium text-teal-400 hover:text-teal-300"
                  >
                    View Case
                  </Link>
                </div>
              </div>
            ))}
          </Card>
        </section>
      )}

      {/* Detail Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-lg p-6 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-base font-bold text-white">Transaction Details</h2>
                <p className="font-mono text-xs text-teal-400">{selected.transaction_id}</p>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.06]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <dt className="text-slate-500">Amount</dt>
                <dd className="mt-0.5 font-mono font-semibold text-white">
                  {formatCurrency(selected.amount)} {selected.currency}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Status</dt>
                <dd className="mt-0.5"><StatusBadge status={selected.status} /></dd>
              </div>
              <div>
                <dt className="text-slate-500">Type</dt>
                <dd className="mt-0.5 text-slate-200">{humanizeLabel(selected.transaction_type)}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Payment Method</dt>
                <dd className="mt-0.5 text-slate-200">
                  {selected.payment_method ? humanizeLabel(selected.payment_method) : "—"}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Reference ID</dt>
                <dd className="mt-0.5 font-mono text-slate-300">{selected.reference_id || "—"}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Provider Ref</dt>
                <dd className="mt-0.5 font-mono text-slate-300">
                  {selected.provider_reference || "None"}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Refunded Amount</dt>
                <dd className="mt-0.5 font-mono text-teal-300">
                  {formatCurrency(selected.refunded_amount || 0)}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Created</dt>
                <dd className="mt-0.5 text-slate-300">{formatDateTime(selected.created_at)}</dd>
              </div>
              {selected.description && (
                <div className="col-span-2">
                  <dt className="text-slate-500">Description</dt>
                  <dd className="mt-0.5 text-slate-200">{selected.description}</dd>
                </div>
              )}
            </dl>
            <div className="flex items-center justify-between border-t border-white/[0.06] pt-4">
              <Link
                to={`/cases/new?transaction_id=${encodeURIComponent(selected.transaction_id)}`}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-teal-400 hover:text-teal-300"
              >
                <AlertCircle className="h-3.5 w-3.5" />
                Report an issue with this transaction
              </Link>
              <Button size="sm" variant="secondary" onClick={() => setSelected(null)}>
                Close
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
