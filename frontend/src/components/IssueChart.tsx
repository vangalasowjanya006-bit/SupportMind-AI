const BAR_COLORS = [
  "bg-teal-500",
  "bg-[#d4af6a]",
  "bg-sky-500",
  "bg-emerald-500",
  "bg-slate-400",
  "bg-rose-400",
];

export function IssueChart({
  data,
  emptyText = "No records available yet.",
}: {
  data: { category: string; count: number }[];
  emptyText?: string;
}) {
  if (!data.length) {
    return (
      <div className="flex h-36 items-center justify-center rounded-xl border border-dashed border-white/[0.08] text-xs text-slate-500">
        {emptyText}
      </div>
    );
  }

  const max = Math.max(...data.map((d) => d.count), 1);
  const total = data.reduce((sum, d) => sum + d.count, 0);

  return (
    <div className="space-y-3.5">
      {data.map((item, idx) => {
        const pct = Math.round((item.count / max) * 100);
        const share = total > 0 ? Math.round((item.count / total) * 100) : 0;
        const barColor = BAR_COLORS[idx % BAR_COLORS.length];
        return (
          <div key={item.category} className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-slate-200">{item.category}</span>
              <span className="font-mono text-slate-400">
                {item.count} ({share}%)
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-white/[0.06]">
              <div
                className={`h-full rounded-full transition-all duration-500 ${barColor}`}
                style={{ width: `${Math.max(pct, 4)}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
