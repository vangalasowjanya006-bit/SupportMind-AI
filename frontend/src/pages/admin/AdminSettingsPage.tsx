import { useEffect, useState } from "react";
import { Cpu, Database, ShieldCheck } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import { Card, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { api } from "../../services/api";
import type { SystemStatus } from "../../types";

export function AdminSettingsPage() {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSystemStatus()
      .then(setStatus)
      .catch((err) => setError((err as Error).message || "Failed to fetch system status."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Checking system configuration..." />;
  if (error) return <ErrorBanner message={error} />;
  if (!status) return null;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-white">System Settings</h2>
        <p className="text-xs text-slate-400">
          Live backend configuration and health status. Secrets and API keys are never exposed.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="space-y-3 p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <Cpu className="h-4 w-4 text-teal-400" />
            AI Provider Configuration
          </div>
          <dl className="space-y-2 text-xs">
            <div className="flex justify-between">
              <dt className="text-slate-400">Active Provider</dt>
              <dd className="font-semibold uppercase text-white">{status.llm_provider}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-400">Primary Model</dt>
              <dd className="font-mono text-teal-300">{status.llm_model}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">API Key Configured</dt>
              <dd><StatusBadge status={status.llm_configured ? "active" : "pending"} /></dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-400">Embedding Model</dt>
              <dd className="font-mono text-slate-200">
                {status.embedding_provider} ({status.embedding_dimensions}d)
              </dd>
            </div>
          </dl>
        </Card>

        <Card className="space-y-3 p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <Database className="h-4 w-4 text-teal-400" />
            Database &amp; Vector Store
          </div>
          <dl className="space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">PostgreSQL Status</dt>
              <dd>
                <StatusBadge status={status.database_status === "available" ? "active" : "failed"} />
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">pgvector Extension</dt>
              <dd><StatusBadge status={status.pgvector_enabled ? "active" : "pending"} /></dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-400">Environment</dt>
              <dd className="font-mono text-slate-200">{status.environment}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-400">Application Version</dt>
              <dd className="font-mono text-slate-200">v{status.version}</dd>
            </div>
          </dl>
        </Card>

        <Card className="space-y-2 p-5 md:col-span-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <ShieldCheck className="h-4 w-4 text-teal-400" />
            Human-in-the-Loop Governance
          </div>
          <p className="text-xs leading-relaxed text-slate-400">
            AI components (Support Assistant, Case Analysis Agent, and Recommendation Agent) are strictly{" "}
            <strong className="text-[#e5c78b]">advisory</strong>. Every consequential decision requires explicit
            administrator approval and is permanently recorded in the audit history.
          </p>
        </Card>
      </div>
    </div>
  );
}
