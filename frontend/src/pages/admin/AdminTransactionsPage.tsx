import { useCallback, useEffect, useState } from "react";
import { CreditCard, Info, Search, X } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, EmptyState, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { formatCurrency, formatDateTime, humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type { PaymentProviderStatus, Transaction } from "../../types";

export function AdminTransactionsPage() {
  const [rows, setRows] = useState<Transaction[]>([]);
  const [payStatus, setPayStatus] = useState<PaymentProviderStatus | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [sandboxFilter, setSandboxFilter] = useState<"all" | "real" | "sandbox">("all");
  const [selected, setSelected] = useState<Transaction | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [txList, pStatus] = await Promise.all([
        api.listTransactions({
          search: search.trim() || undefined,
          status: statusFilter || undefined,
          sandbox_only:
            sandboxFilter === "all" ? undefined : sandboxFilter === "sandbox",
        }),
        api.getPaymentStatus(),
      ]);
      setRows(txList);
      setPayStatus(pStatus);
    } catch (err) {
      setError((err as Error).message || "Failed to load transactions.");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, sandboxFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white">Transactions</h1>
        <p className="text-xs text-slate-400">
          All PostgreSQL transaction records across customers. Real and TEST/SANDBOX records are explicitly separated.
        </p>
      </div>

      {payStatus && (
        <div className="flex items-start gap-3 rounded-xl border border-[#d4af6a]/30 bg-[#d4af6a]/[0.08] p-4 text-xs text-[#e5c78b]">
          <Info className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <div className="font-semibold">
              Payment Provider Status: {payStatus.configured ? `${payStatus.provider} (${payStatus.mode})` : "Not Configured (Simulated Mode)"}
            </div>
            <p className="mt-0.5 text-[#e5c78b]/80">{payStatus.message}</p>
          </div>
        </div>
      )}

      <Card className="flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search TX ID, reference, customer..."
            className="w-full rounded-lg border py-2 pl-9 pr-3 text-xs"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border px-3 py-2 text-xs"
        >
          <option value="">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="pending">Pending</option>
          <option value="failed">Failed</option>
          <option value="refunded">Refunded</option>
          <option value="partially_refunded">Partially Refunded</option>
          <option value="cancelled">Cancelled</option>
        </select>
        <select
          value={sandboxFilter}
          onChange={(e) => setSandboxFilter(e.target.value as "all" | "real" | "sandbox")}
          className="rounded-lg border px-3 py-2 text-xs"
        >
          <option value="all">Real + Sandbox</option>
          <option value="real">Real Only</option>
          <option value="sandbox">TEST/SANDBOX Only</option>
        </select>
      </Card>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card>
          <Spinner label="Loading transactions..." />
        </Card>
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<CreditCard className="h-5 w-5" />}
          title="No transactions found"
          description="No transaction records exist in PostgreSQL yet matching your filters. Customer complaints never auto-create fake transaction rows."
        />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead>
              <tr className="border-b border-white/[0.06] text-[11px] uppercase tracking-wider text-slate-400">
                <th className="px-5 py-3">Transaction ID</th>
                <th className="px-5 py-3">Customer</th>
                <th className="px-5 py-3">Amount</th>
                <th className="px-5 py-3">Method</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Mode</th>
                <th className="px-5 py-3">Created</th>
                <th className="px-5 py-3 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06]">
              {rows.map((tx) => (
                <tr key={tx.transaction_id} className="hover:bg-white/[0.02]">
                  <td className="px-5 py-3 font-mono text-teal-300">{tx.transaction_id}</td>
                  <td className="px-5 py-3">
                    <div className="font-medium text-slate-200">{tx.customer_name || tx.customer_id}</div>
                    <div className="font-mono text-[10px] text-slate-500">{tx.customer_id}</div>
                  </td>
                  <td className="px-5 py-3 font-mono font-semibold text-white">
                    {formatCurrency(tx.amount)}
                  </td>
                  <td className="px-5 py-3 text-slate-400">
                    {tx.payment_method ? humanizeLabel(tx.payment_method) : "—"}
                  </td>
                  <td className="px-5 py-3">
                    <StatusBadge status={tx.status} />
                  </td>
                  <td className="px-5 py-3">
                    {tx.is_sandbox ? (
                      <span className="rounded border border-[#d4af6a]/30 bg-[#d4af6a]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#e5c78b]">
                        TEST/SANDBOX
                      </span>
                    ) : (
                      <span className="text-[11px] text-slate-400">Real</span>
                    )}
                  </td>
                  <td className="px-5 py-3 text-slate-400">{formatDateTime(tx.created_at)}</td>
                  <td className="px-5 py-3 text-right">
                    <Button size="sm" variant="ghost" onClick={() => setSelected(tx)}>
                      Inspect
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <Card className="w-full max-w-lg space-y-4 p-6">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-base font-bold text-white">Transaction Record</h2>
                <p className="font-mono text-xs text-teal-400">{selected.transaction_id}</p>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-white/[0.06]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <pre className="max-h-72 overflow-auto rounded-lg border border-white/[0.06] bg-[#0b0f12] p-3.5 font-mono text-[11px] text-slate-300">
              {JSON.stringify(selected, null, 2)}
            </pre>
            <div className="flex justify-end">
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
