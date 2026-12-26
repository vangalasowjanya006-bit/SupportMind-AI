import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Bell, CheckCheck, History } from "lucide-react";
import { Button, Card, EmptyState, ErrorBanner, Spinner } from "../../components/ui/Primitives";
import { cn, formatRelativeTime } from "../../lib/utils";
import { api } from "../../services/api";
import type { NotificationItem } from "../../types";

function notifyBadgeRefresh() {
  window.dispatchEvent(new Event("eas:notifications-changed"));
}

export function CustomerNotificationsPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [tab, setTab] = useState<"unread" | "history">("unread");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setItems(await api.listNotifications());
    } catch (err) {
      setError((err as Error).message || "Failed to load notifications.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const unreadItems = items.filter((n) => !n.is_read);
  const readItems = items.filter((n) => n.is_read);
  const visibleItems = tab === "unread" ? unreadItems : readItems;

  const markRead = async (n: NotificationItem, openCase = false) => {
    if (!n.is_read) {
      // Optimistically remove from unread list and update header count immediately
      setItems((prev) =>
        prev.map((row) =>
          row.notification_id === n.notification_id ? { ...row, is_read: true } : row
        )
      );
      notifyBadgeRefresh();
      try {
        await api.markNotificationRead(n.notification_id);
        notifyBadgeRefresh();
      } catch (err) {
        setItems((prev) =>
          prev.map((row) =>
            row.notification_id === n.notification_id ? { ...row, is_read: false } : row
          )
        );
        notifyBadgeRefresh();
        setError((err as Error).message || "Failed to mark notification as read.");
        return;
      }
    }
    if (openCase && n.case_id) {
      navigate(`/cases/${n.case_id}`);
    }
  };

  const markAll = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.markAllNotificationsRead();
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
      notifyBadgeRefresh();
    } catch (err) {
      setError((err as Error).message || "Failed to mark notifications as read.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-widest text-cyan-400">
            Updates
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-white">Notifications</h1>
          <p className="mt-1 text-xs text-slate-400">
            Opening any notification marks it as read and moves it to History automatically.
          </p>
        </div>

        {tab === "unread" && unreadItems.length > 0 && (
          <Button size="sm" variant="secondary" loading={busy} onClick={markAll}>
            <CheckCheck className="h-3.5 w-3.5" />
            Mark all as read ({unreadItems.length})
          </Button>
        )}
      </div>

      {/* Unread / History Tabs */}
      <div className="flex items-center gap-2 border-b border-white/[0.08]">
        <button
          type="button"
          onClick={() => setTab("unread")}
          className={cn(
            "inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition",
            tab === "unread"
              ? "border-cyan-400 text-cyan-300"
              : "border-transparent text-slate-400 hover:text-slate-200"
          )}
        >
          <Bell className="h-4 w-4" />
          Unread
          <span
            className={cn(
              "rounded-full px-2 py-0.5 text-[11px] font-semibold",
              unreadItems.length > 0
                ? "bg-cyan-500/20 text-cyan-300"
                : "bg-white/[0.06] text-slate-400"
            )}
          >
            {unreadItems.length}
          </span>
        </button>
        <button
          type="button"
          onClick={() => setTab("history")}
          className={cn(
            "inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition",
            tab === "history"
              ? "border-cyan-400 text-cyan-300"
              : "border-transparent text-slate-400 hover:text-slate-200"
          )}
        >
          <History className="h-4 w-4" />
          History
          <span className="rounded-full bg-white/[0.06] px-2 py-0.5 text-[11px] font-semibold text-slate-400">
            {readItems.length}
          </span>
        </button>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <Card>
          <Spinner label="Loading notifications..." />
        </Card>
      ) : visibleItems.length === 0 ? (
        <EmptyState
          icon={tab === "unread" ? <Bell className="h-5 w-5" /> : <History className="h-5 w-5" />}
          title={tab === "unread" ? "You're all caught up" : "No notification history yet"}
          description={
            tab === "unread"
              ? "No unread notifications. Previously viewed updates are preserved in the History tab."
              : "Notifications you open or mark as read will appear here for future reference."
          }
        />
      ) : (
        <Card className="divide-y divide-white/[0.06] overflow-hidden">
          {visibleItems.map((n) => (
            <div
              key={n.notification_id}
              onClick={() => void markRead(n, Boolean(n.case_id))}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  void markRead(n, Boolean(n.case_id));
                }
              }}
              className={cn(
                "flex cursor-pointer flex-col gap-2 px-5 py-4 transition hover:bg-white/[0.04] sm:flex-row sm:items-start sm:justify-between",
                !n.is_read && "bg-cyan-500/[0.04]"
              )}
            >
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  {!n.is_read && <span className="h-2 w-2 rounded-full bg-cyan-400" />}
                  <span className="text-sm font-semibold text-white">{n.title}</span>
                  <span className="text-[11px] text-slate-500">
                    {formatRelativeTime(n.created_at)}
                  </span>
                </div>
                <p className="text-xs leading-relaxed text-slate-300">{n.message}</p>
              </div>
              <div className="flex shrink-0 items-center gap-2 pt-1 sm:pt-0">
                {n.case_id ? (
                  <span className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400">
                    Open {n.case_id} <ArrowRight className="h-3 w-3" />
                  </span>
                ) : !n.is_read ? (
                  <span className="text-[11px] font-medium text-slate-400">Click to mark read</span>
                ) : null}
              </div>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}
