export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-3 select-none">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-cyan-500/30 bg-[#131a22] shadow-sm shadow-black/40">
        <svg
          viewBox="0 0 32 32"
          className="h-5 w-5"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden="true"
        >
          <path
            d="M16 3L27 9.2V20.8L16 27L5 20.8V9.2L16 3Z"
            stroke="#22d3ee"
            strokeWidth="2"
            strokeLinejoin="round"
            opacity="0.9"
          />
          <path
            d="M10.5 14.2C10.5 11.9 12.9 10.2 16 10.2C19.1 10.2 21.5 11.9 21.5 14.2C21.5 16.5 19.1 18.2 16 18.2H13.5L10.8 20.5V17.3C10.6 16.4 10.5 15.3 10.5 14.2Z"
            fill="url(#eas-grad)"
          />
          <circle cx="13.8" cy="14.2" r="1.2" fill="#090c10" />
          <circle cx="18.2" cy="14.2" r="1.2" fill="#090c10" />
          <defs>
            <linearGradient id="eas-grad" x1="10" y1="10" x2="22" y2="21" gradientUnits="userSpaceOnUse">
              <stop stopColor="#22d3ee" />
              <stop offset="1" stopColor="#8b5cf6" />
            </linearGradient>
          </defs>
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight min-w-0">
          <div className="truncate text-[14px] font-semibold tracking-tight text-slate-100">
            SupportMindAI
          </div>
          <div className="text-[11px] font-medium tracking-wide text-cyan-400/90">
            Financial Support
          </div>
        </div>
      )}
    </div>
  );
}
