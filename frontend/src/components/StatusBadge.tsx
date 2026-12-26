import { cn, humanizeLabel } from "../lib/utils";

const STATUS_STYLES: Record<string, string> = {
  resolved: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  approved: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  accepted: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  indexed: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  active: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  completed: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  refunded: "bg-cyan-500/15 text-cyan-300 ring-cyan-500/30",
  partially_refunded: "bg-sky-500/15 text-sky-300 ring-sky-500/30",
  open: "bg-sky-500/15 text-sky-300 ring-sky-500/30",
  in_progress: "bg-indigo-500/15 text-indigo-300 ring-indigo-500/30",
  overridden: "bg-violet-500/15 text-violet-300 ring-violet-500/30",
  pending_review: "bg-violet-500/15 text-violet-300 ring-violet-500/30",
  awaiting_approval: "bg-violet-500/15 text-violet-300 ring-violet-500/30",
  pending: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  waiting_for_customer: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  waiting_for_info: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  simulated: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  high: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  escalated: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  approval_rejected: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  rejected: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  failed: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  suspended: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  urgent: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  normal: "bg-slate-500/15 text-slate-300 ring-slate-500/30",
  low: "bg-slate-700/40 text-slate-400 ring-slate-600/40",
  closed: "bg-slate-700/40 text-slate-400 ring-slate-600/40",
  cancelled: "bg-slate-700/40 text-slate-400 ring-slate-600/40",
  inactive: "bg-slate-700/40 text-slate-400 ring-slate-600/40",
};

const LABEL_MAP: Record<string, string> = {
  awaiting_approval: "Pending Admin Decision",
  under_review: "Under Review",
  waiting_for_customer: "Waiting for Customer",
  waiting_for_info: "Waiting for Info",
  pending_review: "Pending Review",
  in_progress: "In Progress",
  approval_rejected: "Rejected",
  partially_refunded: "Partially Refunded",
  successful: "Successful",
};

const CUSTOMER_LABEL_MAP: Record<string, string> = {
  open: "Submitted",
  under_review: "Under Review",
  awaiting_approval: "Under Review",
  waiting_for_customer: "Waiting for Your Response",
  in_progress: "In Progress",
  escalated: "Escalated",
  resolved: "Resolved",
  closed: "Closed",
};

export function StatusBadge({
  status,
  customerFacing = false,
  className,
}: {
  status: string;
  customerFacing?: boolean;
  className?: string;
}) {
  const key = status.toLowerCase();
  const style = STATUS_STYLES[key] || "bg-slate-700/40 text-slate-300 ring-slate-600/40";
  const label = customerFacing
    ? CUSTOMER_LABEL_MAP[key] || LABEL_MAP[key] || humanizeLabel(status)
    : LABEL_MAP[key] || humanizeLabel(status);
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset whitespace-nowrap",
        style,
        className
      )}
    >
      {label}
    </span>
  );
}
