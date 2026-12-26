import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ChevronLeft, ChevronRight, History, Search } from "lucide-react";
import { Button, Card, EmptyState, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { formatDateTime, humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type { AuditHistoryPage } from "../../types";

export function AdminAuditHistoryPage() {
  const [data, setData] = useState<AuditHistoryPage | null>(null);
  const [search, setSearch] = useState("");
  const [eventType, setEventType] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(
        await api.listAuditEvents({
          search: search.trim() || undefined,
          event_type: eventType.trim() || undefined,
          page,
          page_size: 25,
        })
      );
    } catch (err) {
      setError((err as Error).message || "Failed to load audit history.");
    } finally {
      setLoading(false);
    }
  }, [search, eventType, page]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white">Audit History</h1>
        <p className="text-xs text-slate-400">
          Immutable log of security, case, approval, refund, and AI recommendation events stored in PostgreSQL.
        </p>
      </div>

      <Card className="flex flex-wrap items-center gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search actor, case ID, event type, details..."
            className="w-full rounded-lg border py-2 pl-9 pr-3 text-xs"
          />
        </div>
        <input
          type="text"
          value={eventType}
          onChange={(e) => {
            setPage(1);
            setEventType(e.target.value);
          }}
          placeholder="Filter exact event type..."
          className="rounded-lg border px-3 py-2 text-xs"
        />
      </Card>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card>
          <Spinner label="Loading audit log..." />
        </Card>
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          icon={<History className="h-5 w-5" />}
          title="No audit events found"
          description="No audit log entries match your current filter."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-xs">
              <thead>
                <tr className="border-b border-white/[0.06] text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="px-5 py-3">Timestamp</th>
                  <th className="px-5 py-3">Event</th>
                  <th className="px-5 py-3">Actor</th>
                  <th className="px-5 py-3">Case</th>
                  <th className="px-5 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {data.items.map((ev) => (
                  <tr key={ev.id} className="align-top hover:bg-white/[0.02]">
                    <td className="px-5 py-3 whitespace-nowrap text-slate-400">
                      {formatDateTime(ev.created_at)}
                    </td>
                    <td className="px-5 py-3">
                      <span className="rounded bg-[#182026] px-2 py-0.5 font-medium text-slate-200 ring-1 ring-inset ring-white/[0.08]">
                        {humanizeLabel(ev.event_type)}
                      </span>
                    </td>
                    <td className="px-5 py-3">
                      <div className="font-medium text-slate-200">{ev.actor}</div>
                      <div className="text-[10px] uppercase text-slate-500">{ev.actor_role}</div>
                    </td>
                    <td className="px-5 py-3">
                      {ev.case_id ? (
                        <Link
                          to={`/admin/cases/${ev.case_id}`}
                          className="font-mono text-teal-400 hover:underline"
                        >
                          {ev.case_id}
                        </Link>
                      ) : (
                        <span className="text-slate-600">—</span>
                      )}
                    </td>
                    <td className="px-5 py-3 font-mono text-[10px] text-slate-400 max-w-sm truncate">
                      {JSON.stringify(ev.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-white/[0.06] px-5 py-3 text-xs text-slate-400">
            <span>
              Showing page <strong className="text-white">{data.page}</strong> of{" "}
              <strong className="text-white">{data.total_pages}</strong> ({data.total_count} total events)
            </span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={data.page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Prev
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={data.page >= data.total_pages}
                onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
