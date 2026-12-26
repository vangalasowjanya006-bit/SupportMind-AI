import { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Database, Eye, Search, ShieldCheck, X } from "lucide-react";
import { Button, Card, EmptyState, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { cn, humanizeLabel } from "../../lib/utils";
import { api } from "../../services/api";
import type {
  ExplorerRecordDetail,
  ExplorerTablePage,
  ExplorerTableSummary,
} from "../../types";

export function AdminDatabaseExplorerPage() {
  const [tables, setTables] = useState<ExplorerTableSummary[]>([]);
  const [activeTable, setActiveTable] = useState<string>("support_cases");
  const [pageData, setPageData] = useState<ExplorerTablePage | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [loadingTables, setLoadingTables] = useState(true);
  const [loadingRows, setLoadingRows] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [detail, setDetail] = useState<ExplorerRecordDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  useEffect(() => {
    setLoadingTables(true);
    api
      .listExplorerTables()
      .then((list) => {
        setTables(list);
        if (list.length > 0 && !list.some((t) => t.table_name === activeTable)) {
          setActiveTable(list[0].table_name);
        }
      })
      .catch((err) => setError(err.message || "Failed to load database tables."))
      .finally(() => setLoadingTables(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadRows = useCallback(async () => {
    if (!activeTable) return;
    setLoadingRows(true);
    setError(null);
    try {
      const data = await api.getExplorerTable(activeTable, {
        search: search.trim() || undefined,
        status: statusFilter || undefined,
        page,
        page_size: 15,
      });
      setPageData(data);
    } catch (err) {
      setError((err as Error).message || "Failed to load table records.");
    } finally {
      setLoadingRows(false);
    }
  }, [activeTable, search, statusFilter, page]);

  useEffect(() => {
    void loadRows();
  }, [loadRows]);

  const selectTable = (name: string) => {
    setActiveTable(name);
    setSearch("");
    setStatusFilter("");
    setPage(1);
  };

  const inspectRecord = async (row: Record<string, unknown>) => {
    const idCol = pageData?.columns[0];
    if (!idCol || row[idCol] === undefined || row[idCol] === null) return;
    setLoadingDetail(true);
    setError(null);
    try {
      const res = await api.getExplorerRecord(activeTable, String(row[idCol]));
      setDetail(res);
    } catch (err) {
      setError((err as Error).message || "Failed to inspect record.");
    } finally {
      setLoadingDetail(false);
    }
  };

  const activeMeta = tables.find((t) => t.table_name === activeTable);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Data &amp; Records Explorer
          </h1>
          <p className="text-xs text-slate-400">
            Read-only view of actual PostgreSQL tables and live row counts. Passwords, hashes,
            API keys, tokens, and raw vector arrays are strictly hidden.
          </p>
        </div>
        <div className="inline-flex items-center gap-1.5 rounded-lg border border-teal-500/25 bg-teal-500/10 px-3 py-1.5 text-[11px] font-medium text-teal-300">
          <ShieldCheck className="h-3.5 w-3.5" />
          Read-only · Admin Authorized
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-6 lg:grid-cols-[270px_1fr]">
        {/* Table List */}
        <Card className="overflow-hidden">
          <div className="border-b border-white/[0.08] px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            PostgreSQL Tables ({tables.length})
          </div>
          {loadingTables ? (
            <Spinner label="Counting rows..." />
          ) : (
            <div className="divide-y divide-white/[0.05]">
              {tables.map((t) => (
                <button
                  key={t.table_name}
                  onClick={() => selectTable(t.table_name)}
                  className={cn(
                    "flex w-full items-center justify-between px-4 py-3 text-left transition",
                    activeTable === t.table_name
                      ? "bg-teal-500/15 text-teal-200"
                      : "text-slate-300 hover:bg-white/[0.04]"
                  )}
                >
                  <div className="min-w-0 pr-2">
                    <div className="truncate text-xs font-semibold">{t.label}</div>
                    <div className="truncate font-mono text-[10px] text-slate-500">
                      {t.table_name}
                    </div>
                  </div>
                  <span
                    className={cn(
                      "shrink-0 rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold",
                      t.is_empty
                        ? "bg-white/[0.05] text-slate-500"
                        : "bg-teal-500/15 text-teal-300"
                    )}
                  >
                    {t.is_empty ? "empty" : t.row_count}
                  </span>
                </button>
              ))}
            </div>
          )}
        </Card>

        {/* Table Records */}
        <div className="min-w-0 space-y-4">
          <Card className="p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-white">
                  {activeMeta?.label || activeTable}
                </h2>
                <p className="text-xs text-slate-400">{activeMeta?.description}</p>
              </div>
              {pageData && (
                <span className="font-mono text-xs text-slate-400">
                  {pageData.total_count} row(s)
                </span>
              )}
            </div>

            <div className="flex flex-col gap-3 sm:flex-row">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder={`Search ${activeMeta?.label || activeTable}...`}
                  className="w-full rounded-lg border py-2 pl-9 pr-3 text-xs"
                />
              </div>
              {pageData && pageData.available_statuses.length > 0 && (
                <select
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value);
                    setPage(1);
                  }}
                  className="rounded-lg border px-3 py-2 text-xs"
                >
                  <option value="">All Values</option>
                  {pageData.available_statuses.map((s) => (
                    <option key={s} value={s}>
                      {humanizeLabel(s)}
                    </option>
                  ))}
                </select>
              )}
            </div>
          </Card>

          {loadingRows ? (
            <Card>
              <Spinner label="Querying table records..." />
            </Card>
          ) : !pageData || pageData.rows.length === 0 ? (
            <EmptyState
              icon={<Database className="h-5 w-5" />}
              title={`No records in ${activeMeta?.label || activeTable}`}
              description="This PostgreSQL table currently contains no matching rows."
            />
          ) : (
            <Card className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-white/[0.08] bg-[#0f1419] text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    <tr>
                      {pageData.columns.map((col) => (
                        <th key={col} className="px-4 py-3 whitespace-nowrap">
                          {col}
                        </th>
                      ))}
                      <th className="px-4 py-3 text-right whitespace-nowrap">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.06]">
                    {pageData.rows.map((row, idx) => (
                      <tr key={idx} className="hover:bg-white/[0.03]">
                        {pageData.columns.map((col) => (
                          <td
                            key={col}
                            className="max-w-[220px] truncate px-4 py-3 font-mono text-[11px] text-slate-300"
                          >
                            {row[col] === null || row[col] === undefined
                              ? "—"
                              : typeof row[col] === "boolean"
                                ? row[col]
                                  ? "true"
                                  : "false"
                                : String(row[col])}
                          </td>
                        ))}
                        <td className="px-4 py-3 text-right whitespace-nowrap">
                          <button
                            onClick={() => void inspectRecord(row)}
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-400 hover:text-teal-300"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            View
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {pageData.total_pages > 1 && (
                <div className="flex items-center justify-between border-t border-white/[0.08] px-4 py-3 text-xs text-slate-400">
                  <span>
                    Page {pageData.page} of {pageData.total_pages}
                  </span>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={pageData.page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                    >
                      <ChevronLeft className="h-3.5 w-3.5" />
                      Prev
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={pageData.page >= pageData.total_pages}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      Next
                      <ChevronRight className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              )}
            </Card>
          )}
        </div>
      </div>

      {/* Record Inspection Modal */}
      {(detail || loadingDetail) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <Card className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden shadow-2xl">
            <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-4">
              <div>
                <h3 className="text-sm font-semibold text-white">
                  Record Inspector · {detail?.table_name}
                </h3>
                {detail && (
                  <p className="font-mono text-[11px] text-teal-400">{detail.record_id}</p>
                )}
              </div>
              <button
                onClick={() => setDetail(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-white/[0.06] hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
              {loadingDetail ? (
                <Spinner label="Loading record..." />
              ) : (
                detail && (
                  <>
                    {Object.keys(detail.relationships).length > 0 && (
                      <div className="flex flex-wrap gap-2">
                        {Object.entries(detail.relationships).map(([k, v]) => (
                          <span
                            key={k}
                            className="rounded-md border border-teal-500/25 bg-teal-500/10 px-2.5 py-1 font-mono text-[11px] text-teal-300"
                          >
                            {k}: {String(v)}
                          </span>
                        ))}
                      </div>
                    )}
                    <pre className="overflow-x-auto whitespace-pre-wrap rounded-lg border border-white/[0.06] bg-[#0b0f12] p-4 font-mono text-[11px] leading-relaxed text-slate-300">
                      {JSON.stringify(detail.record, null, 2)}
                    </pre>
                  </>
                )
              )}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
