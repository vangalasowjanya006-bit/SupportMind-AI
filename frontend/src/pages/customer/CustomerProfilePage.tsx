import React, { useEffect, useState } from "react";
import { CheckCircle2, Save, User } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, ErrorBanner } from "../../components/ui/Primitives";
import { useAuth } from "../../contexts/AuthContext";
import { formatDateTime } from "../../lib/utils";
import { api } from "../../services/api";

const PLANS = ["Standard", "Pro Monthly", "Pro Annual", "Enterprise"];

export function CustomerProfilePage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [plan, setPlan] = useState(user?.plan || "Standard");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    setFullName(user?.full_name || "");
    if (user?.plan) setPlan(user.plan);
  }, [user]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (fullName.trim().length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }
    setSaving(true);
    try {
      await api.updateProfile({ full_name: fullName.trim(), plan });
      await refreshUser();
      setSuccess("Your profile has been updated in PostgreSQL.");
    } catch (err) {
      setError((err as Error).message || "Failed to update profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-widest text-teal-400">
          Account
        </p>
        <h1 className="text-2xl font-bold tracking-tight text-white">My Profile</h1>
        <p className="mt-1 text-xs text-slate-400">
          View and update your account details. Changes persist directly to PostgreSQL.
        </p>
      </div>

      <Card className="p-6">
        <div className="mb-6 flex flex-wrap items-center gap-4 border-b border-white/[0.06] pb-5">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-teal-500/30 bg-teal-500/15 text-lg font-bold text-teal-300">
            {user?.full_name?.[0]?.toUpperCase() || <User className="h-5 w-5" />}
          </div>
          <div className="space-y-1">
            <div className="text-base font-semibold text-white">{user?.full_name}</div>
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <span>{user?.email}</span>
              {user?.customer_id && (
                <span className="rounded bg-white/[0.06] px-2 py-0.5 font-mono text-[11px] text-teal-300">
                  {user.customer_id}
                </span>
              )}
              <StatusBadge status={user?.account_status || (user?.is_active ? "active" : "inactive")} />
            </div>
          </div>
        </div>

        {error && (
          <div className="mb-4">
            <ErrorBanner message={error} />
          </div>
        )}
        {success && (
          <div className="mb-4 flex items-center gap-2 rounded-lg border border-teal-500/30 bg-teal-500/10 px-4 py-2.5 text-xs text-teal-200">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-teal-400" />
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="profile-name" className="mb-1.5 block text-xs font-medium text-slate-300">
                Full Name
              </label>
              <input
                id="profile-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg border px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label htmlFor="profile-email" className="mb-1.5 block text-xs font-medium text-slate-300">
                Email Address
              </label>
              <input
                id="profile-email"
                type="email"
                disabled
                value={user?.email || ""}
                className="w-full cursor-not-allowed rounded-lg border border-white/[0.06] bg-[#0f1519] px-3.5 py-2.5 text-sm text-slate-400"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="profile-plan" className="mb-1.5 block text-xs font-medium text-slate-300">
                Subscription Plan
              </label>
              <select
                id="profile-plan"
                value={plan}
                onChange={(e) => setPlan(e.target.value)}
                className="w-full rounded-lg border px-3.5 py-2.5 text-sm"
              >
                {PLANS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Member Since
              </label>
              <div className="rounded-lg border border-white/[0.06] bg-[#0f1519] px-3.5 py-2.5 text-sm text-slate-300">
                {formatDateTime(user?.created_at)}
              </div>
            </div>
          </div>

          <div className="flex justify-end border-t border-white/[0.06] pt-4">
            <Button type="submit" loading={saving}>
              <Save className="h-4 w-4" />
              Save Changes
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
