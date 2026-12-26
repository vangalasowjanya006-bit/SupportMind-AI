import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BarChart3, Database, ExternalLink, History, Settings } from "lucide-react";
import { IssueChart } from "../../components/IssueChart";
import { Card, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { api } from "../../services/api";
import type { PublicDatasetOverview } from "../../types";
import { AdminAuditHistoryPage } from "./AdminAuditHistoryPage";
import { AdminDatabaseExplorerPage } from "./AdminDatabaseExplorerPage";
import { AdminReportsPage } from "./AdminReportsPage";
import { AdminSettingsPage } from "./AdminSettingsPage";

type TabKey = "reports" | "audit" | "database" | "settings";

export function AdminReportsSettingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = (searchParams.get("tab") as TabKey) || "reports";
  const [tab, setTab] = useState<TabKey>(
    ["reports", "audit", "database", "settings"].includes(initialTab) ? initialTab : "reports"
  );
  const [pubData, setPubData] = useState<PublicDatasetOverview | null>(null);
  const [pubError, setPubError] = useState<string | null>(null);

  useEffect(() => {
    const paramTab = searchParams.get("tab") as TabKey;
    if (paramTab && ["reports", "audit", "database", "settings"].includes(paramTab)) {
      setTab(paramTab);
    }
  }, [searchParams]);

  useEffect(() => {
    if (tab === "reports") {
      api
        .getPublicDatasetOverview()
        .then(setPubData)
        .catch((err) => setPubError((err as Error).message || "Could not load public dataset stats."));
    }
  }, [tab]);

  const switchTab = (next: TabKey) => {
    setTab(next);
    setSearchParams({ tab: next });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] pb-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Reports &amp; Settings</h1>
          <p className="text-xs text-slate-400">
            Support analytics, public complaint dataset summary, audit trail, database browser, and system configuration.
          </p>
        </div>

        <div className="inline-flex flex-wrap rounded-lg border border-white/[0.08] bg-[#12181d] p-1">
          {[
            { key: "reports" as TabKey, label: "Reports", icon: BarChart3 },
            { key: "audit" as TabKey, label: "Audit History", icon: History },
            { key: "database" as TabKey, label: "Database", icon: Database },
            { key: "settings" as TabKey, label: "Settings", icon: Settings },
          ].map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              onClick={() => switchTab(key)}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
                tab === key
                  ? "bg-teal-500 text-[#051414]"
                  : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>
      </div>

      {tab === "reports" && (
        <div className="space-y-8">
          <AdminReportsPage />

          {/* Public Dataset Section */}
          <Card className="p-6 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-sm font-semibold text-white">
                    Public Reference Dataset ({pubData?.dataset_name || "Bitext Customer Support Dataset"})
                  </h2>
                  <span className="rounded border border-[#d4af6a]/30 bg-[#d4af6a]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#e5c78b]">
                    PUBLIC DATASET
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  Historical complaint narratives kept separate from registered customer accounts for classification evaluation &amp; reporting.
                </p>
              </div>
              {pubData?.source_url && (
                <a
                  href={pubData.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-xs font-medium text-teal-400 hover:underline"
                >
                  Official API Source <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>

            {pubError && <ErrorBanner message={pubError} />}
            {!pubData ? (
              <Spinner label="Loading public dataset summary..." />
            ) : pubData.total_records === 0 ? (
              <p className="text-xs text-slate-500">
                No public dataset records imported yet. Run `python -m app.database.import_public_dataset`.
              </p>
            ) : (
              <div className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-3 text-xs">
                  <div className="rounded-lg border border-white/[0.06] bg-[#182026] p-3">
                    <div className="text-slate-400">Imported Records</div>
                    <div className="mt-1 font-mono text-2xl font-bold text-white">{pubData.total_records}</div>
                  </div>
                  <div className="rounded-lg border border-white/[0.06] bg-[#182026] p-3">
                    <div className="text-slate-400">Publisher</div>
                    <div className="mt-1 font-medium text-slate-200">{pubData.publisher}</div>
                  </div>
                  <div className="rounded-lg border border-white/[0.06] bg-[#182026] p-3">
                    <div className="text-slate-400">License</div>
                    <div className="mt-1 font-medium text-teal-300">{pubData.license}</div>
                  </div>
                </div>
                <IssueChart
                  data={pubData.by_category.slice(0, 8)}
                  emptyText="No public dataset categories available."
                />
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "audit" && <AdminAuditHistoryPage />}
      {tab === "database" && <AdminDatabaseExplorerPage />}
      {tab === "settings" && <AdminSettingsPage />}
    </div>
  );
}
