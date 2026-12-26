import { useCallback, useEffect, useState } from "react";
import { BarChart3, Calendar, Info } from "lucide-react";
import { IssueChart } from "../../components/IssueChart";
import { StatusBadge } from "../../components/StatusBadge";
import { Card, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type { ReportsOverview } from "../../types";

function TrendBarChart({
  data,
  colorClass,
  label,
}: {
  data: { date: string; count: number }[];
  colorClass: string;
  label: string;
}) {
  if (!data.length) {
    return (
      <div className="flex h-36 items-center justify-center rounded-xl border border-dashed border-white/[0.08] text-xs text-slate-500">
        No {label.toLowerCase()} records in this reporting period.
      </div>
    );
  }
  const max = Math.max(...data.map((d) => d.count), 1);
  return (
    <div className="space-y-2">
      <div className="flex h-36 items-end gap-2 border-b border-l border-white/[0.08] px-3 pb-1 pt-4">
        {data.map((point) => {
          const hPct = Math.max(Math.round((point.count / max) * 100), 8);
          return (
            <div
              key={point.date}
              className="flex flex-1 flex-col items-center justify-end gap-1 h-full"
              title={`${point.date}: ${point.count}`}
            >
              <span className="font-mono text-[10px] text-slate-300">{point.count}</span>
              <div
                className={`w-full max-w-[36px] rounded-t transition-all ${colorClass}`}
                style={{ height: `${hPct}%` }}
              />
            </div>
          );
        })}
      </div>
      <div className="flex justify-between px-3 font-mono text-[10px] text-slate-500">
        {data.map((point) => (
          <span key={point.date} className="truncate">
            {point.date.slice(5)}
          </span>
        ))}
      </div>
    </div>
  );
}

export function AdminReportsPage() {
  const [rangeKey, setRangeKey] = useState("all");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [data, setData] = useState<ReportsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getReportsOverview({
        range: startDate || endDate ? undefined : rangeKey,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      });
      setData(res);
    } catch (err) {
      setError((err as Error).message || "Failed to load reports.");
    } finally {
      setLoading(false);
    }
  }, [rangeKey, startDate, endDate]);

  useEffect(() => {
    void load();
  }, [load]);

  const avgResLabel =
    data?.avg_resolution_hours !== null && data?.avg_resolution_hours !== undefined
      ? data.avg_resolution_hours < 1
        ? `${Math.round(data.avg_resolution_hours * 60)} min`
        : `${data.avg_resolution_hours.toFixed(1)} hrs`
      : "N/A";

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Support Analytics &amp; Reports
          </h1>
          <p className="text-xs text-slate-400">
            Real PostgreSQL aggregations — no fabricated trends, sample percentages, or invented averages.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {[
            { key: "7d", label: "7 Days" },
            { key: "30d", label: "30 Days" },
            { key: "90d", label: "90 Days" },
            { key: "all", label: "All Time" },
          ].map((opt) => (
            <button
              key={opt.key}
              onClick={() => {
                setStartDate("");
                setEndDate("");
                setRangeKey(opt.key);
              }}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                !startDate && !endDate && rangeKey === opt.key
                  ? "bg-teal-500 text-[#051414]"
                  : "border border-white/[0.1] bg-[#182026] text-slate-300 hover:bg-[#1f2a32]"
              }`}
            >
              {opt.label}
            </button>
          ))}
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            aria-label="Start date"
            className="rounded-lg border px-2.5 py-1.5 text-xs"
          />
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            aria-label="End date"
            className="rounded-lg border px-2.5 py-1.5 text-xs"
          />
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card>
          <Spinner label="Computing report metrics from PostgreSQL..." />
        </Card>
      ) : !data ? null : (
        <>
          <div className="inline-flex items-center gap-2 rounded-lg border border-white/[0.08] bg-[#12181d] px-3 py-1.5 text-xs text-slate-300">
            <Calendar className="h-3.5 w-3.5 text-teal-400" />
            Reporting Period: <strong className="text-white">{data.period_label}</strong>
          </div>

          {/* Core Summary Cards with plain-language explanations */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                label: "Total Cases Received",
                value: data.total_cases,
                help: "Number of customer cases created during this period.",
              },
              {
                label: "Open vs Resolved",
                value: `${data.open_cases + data.in_progress_cases} / ${data.resolved_cases + data.closed_cases}`,
                help: "Active tickets (open + in progress) compared with resolved/closed tickets.",
              },
              {
                label: "Average Resolution Time",
                value: avgResLabel,
                help:
                  data.resolved_with_duration_count > 0
                    ? `Mean time from creation to resolution across ${data.resolved_with_duration_count} resolved case(s).`
                    : "Not computed because no cases have a recorded resolution timestamp yet.",
              },
              {
                label: "Pending Approvals",
                value: data.pending_approvals,
                help: "Refund or escalation actions currently awaiting admin review.",
              },
            ].map((m) => (
              <Card key={m.label} className="p-5 space-y-2">
                <div className="text-xs font-medium text-slate-400">{m.label}</div>
                <div className="font-mono text-2xl font-bold text-white">{m.value}</div>
                <p className="flex items-start gap-1.5 text-[11px] leading-relaxed text-slate-500">
                  <Info className="mt-0.5 h-3 w-3 shrink-0 text-slate-600" />
                  <span>{m.help}</span>
                </p>
              </Card>
            ))}
          </div>

          {/* Category & Priority */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-6">
              <h2 className="text-sm font-semibold text-slate-100">Cases by Category</h2>
              <p className="mb-4 text-xs text-slate-400">
                Which problem areas customers report most frequently.
              </p>
              <IssueChart
                data={data.cases_by_category}
                emptyText="No cases in the selected reporting period."
              />
            </Card>
            <Card className="p-6">
              <h2 className="text-sm font-semibold text-slate-100">Cases by Priority</h2>
              <p className="mb-4 text-xs text-slate-400">
                Urgency distribution across cases received in this period.
              </p>
              <IssueChart
                data={data.cases_by_priority.map((p) => ({
                  category: humanizeLabel(p.priority),
                  count: p.count,
                }))}
                emptyText="No priority records in the selected reporting period."
              />
            </Card>
          </div>

          {/* Trends over time */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-6 space-y-3">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-teal-400" />
                <div>
                  <h2 className="text-sm font-semibold text-slate-100">Case Creation Trend</h2>
                  <p className="text-[11px] text-slate-400">Daily count of newly created cases (UTC date).</p>
                </div>
              </div>
              <TrendBarChart
                data={data.creation_trend}
                colorClass="bg-teal-500"
                label="creation"
              />
            </Card>

            <Card className="p-6 space-y-3">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-[#e5c78b]" />
                <div>
                  <h2 className="text-sm font-semibold text-slate-100">Case Resolution Trend</h2>
                  <p className="text-[11px] text-slate-400">Daily count of cases marked resolved or closed.</p>
                </div>
              </div>
              <TrendBarChart
                data={data.resolution_trend}
                colorClass="bg-[#d4af6a]"
                label="resolution"
              />
            </Card>
          </div>

          {/* Registrations & Decision Outcomes */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-6 space-y-3">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-sky-400" />
                <div>
                  <h2 className="text-sm font-semibold text-slate-100">Customer Registrations Over Time</h2>
                  <p className="text-[11px] text-slate-400">Daily count of customer accounts created.</p>
                </div>
              </div>
              <TrendBarChart
                data={data.registrations_trend || []}
                colorClass="bg-sky-500"
                label="registration"
              />
            </Card>

            <Card className="p-6 space-y-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-100">AI Recommendation Outcomes</h2>
                <p className="text-[11px] text-slate-400">Breakdown of pending vs admin-reviewed AI insights.</p>
              </div>
              {!data.recommendation_outcomes?.length ? (
                <p className="py-8 text-center text-xs text-slate-500">No AI recommendations in period.</p>
              ) : (
                <div className="space-y-2">
                  {data.recommendation_outcomes.map((r) => (
                    <div key={r.status} className="flex items-center justify-between rounded-lg border border-white/[0.06] bg-[#182026] px-4 py-2.5 text-xs">
                      <StatusBadge status={r.status} />
                      <span className="font-mono font-bold text-white">{r.count}</span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>

          {/* Status & Customer Workload */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-6">
              <h2 className="text-sm font-semibold text-slate-100">Status Distribution</h2>
              <p className="mb-4 text-xs text-slate-400">
                Breakdown by current workflow status.
              </p>
              {data.cases_by_status.length === 0 ? (
                <p className="py-8 text-center text-xs text-slate-500">No data in period.</p>
              ) : (
                <div className="space-y-2">
                  {data.cases_by_status.map((s) => (
                    <div
                      key={s.status}
                      className="flex items-center justify-between rounded-lg border border-white/[0.06] bg-[#182026] px-4 py-2.5 text-xs"
                    >
                      <StatusBadge status={s.status} />
                      <span className="font-mono font-bold text-white">{s.count}</span>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="overflow-hidden">
              <div className="border-b border-white/[0.08] px-6 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Customer Workload</h2>
                <p className="text-xs text-slate-400">
                  Actual case counts per customer in the selected period.
                </p>
              </div>
              {data.customer_workload.length === 0 ? (
                <p className="px-6 py-10 text-center text-xs text-slate-500">
                  No customer activity in this period.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#0f1419] text-slate-400">
                      <tr>
                        <th className="px-5 py-2.5">Customer</th>
                        <th className="px-5 py-2.5 text-right">Open</th>
                        <th className="px-5 py-2.5 text-right">Resolved</th>
                        <th className="px-5 py-2.5 text-right">Total</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.06]">
                      {data.customer_workload.map((row) => (
                        <tr key={row.customer_id}>
                          <td className="px-5 py-3">
                            <div className="font-medium text-slate-200">{row.customer_name}</div>
                            <div className="font-mono text-[10px] text-slate-500">
                              {row.customer_id}
                            </div>
                          </td>
                          <td className="px-5 py-3 text-right font-mono text-[#e5c78b]">
                            {row.open_cases}
                          </td>
                          <td className="px-5 py-3 text-right font-mono text-teal-400">
                            {row.resolved_cases}
                          </td>
                          <td className="px-5 py-3 text-right font-mono font-bold text-white">
                            {row.total_cases}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
