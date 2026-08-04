// Dashboard summary: total / unlocked / locked counts from
// `GET /api/v1/reports` additive summary fields.
export interface DashboardStatsProps {
  total: number;
  unlockedCount: number;
  lockedCount: number;
}

type StatTone = "ink" | "success" | "bloom";

function StatIcon({ tone }: { tone: StatTone }) {
  const className =
    tone === "success"
      ? "text-success"
      : tone === "bloom"
        ? "text-bloom"
        : "text-ink";

  if (tone === "success") {
    return (
      <svg className={className} viewBox="0 0 24 24" width="20" height="20" fill="none" aria-hidden>
        <rect x="5" y="11" width="14" height="10" rx="2" stroke="currentColor" strokeWidth="1.6" />
        <path
          d="M8 11V8a4 4 0 0 1 8 0"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
        <circle cx="12" cy="16" r="1.25" fill="currentColor" />
      </svg>
    );
  }

  if (tone === "bloom") {
    return (
      <svg className={className} viewBox="0 0 24 24" width="20" height="20" fill="none" aria-hidden>
        <rect x="5" y="11" width="14" height="10" rx="2" stroke="currentColor" strokeWidth="1.6" />
        <path
          d="M8 11V8a4 4 0 1 1 8 0v3"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
        <circle cx="12" cy="16" r="1.25" fill="currentColor" />
      </svg>
    );
  }

  return (
    <svg className={className} viewBox="0 0 24 24" width="20" height="20" fill="none" aria-hidden>
      <path
        d="M7 7.5h10a1.5 1.5 0 0 1 1.5 1.5v10A1.5 1.5 0 0 1 17 20.5H7A1.5 1.5 0 0 1 5.5 19V9A1.5 1.5 0 0 1 7 7.5Z"
        stroke="currentColor"
        strokeWidth="1.6"
      />
      <path d="M9 7.5V6a3 3 0 0 1 6 0v1.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      <path d="M9 13.5h6M9 16.5h4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

function StatCell({
  label,
  value,
  tone = "ink",
}: {
  label: string;
  value: number;
  tone?: StatTone;
}) {
  const shell =
    tone === "success"
      ? "border-[color-mix(in_srgb,var(--color-success)_22%,var(--color-mist))] bg-[linear-gradient(160deg,color-mix(in_srgb,var(--color-success)_10%,#fff)_0%,var(--color-canvas)_70%)]"
      : tone === "bloom"
        ? "border-[color-mix(in_srgb,var(--color-bloom)_24%,var(--color-mist))] bg-[linear-gradient(160deg,color-mix(in_srgb,var(--color-bloom)_12%,#fff)_0%,var(--color-canvas)_70%)]"
        : "border-mist bg-[linear-gradient(160deg,#ffffff_0%,color-mix(in_srgb,var(--color-mist)_45%,#fff)_100%)]";

  const valueClass =
    tone === "success" ? "text-success" : tone === "bloom" ? "text-bloom" : "text-ink";

  const iconShell =
    tone === "success"
      ? "bg-[color-mix(in_srgb,var(--color-success)_14%,var(--color-canvas))]"
      : tone === "bloom"
        ? "bg-[color-mix(in_srgb,var(--color-bloom)_14%,var(--color-canvas))]"
        : "bg-[color-mix(in_srgb,var(--color-mist)_70%,#fff)]";

  return (
    <div
      className={[
        "relative flex flex-col gap-md min-w-0 p-lg rounded-lg border shadow-sm overflow-hidden",
        "transition duration-150 hover:-translate-y-0.5 hover:shadow-md",
        shell,
      ].join(" ")}
    >
      <div className="flex items-center justify-between gap-md">
        <span className="font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
          {label}
        </span>
        <span
          className={`inline-flex items-center justify-center w-9 h-9 rounded-full shrink-0 ${iconShell}`}
          aria-hidden="true"
        >
          <StatIcon tone={tone} />
        </span>
      </div>
      <span
        className={`text-[clamp(2rem,4vw,2.75rem)] font-[600] tracking-[-0.04em] leading-none tabular-nums ${valueClass}`}
      >
        {value}
      </span>
    </div>
  );
}

export function DashboardStats({ total, unlockedCount, lockedCount }: DashboardStatsProps) {
  return (
    <div
      className="grid grid-cols-3 max-sm:grid-cols-1 gap-md"
      aria-label="Report summary"
    >
      <StatCell label="Total reports" value={total} />
      <StatCell label="Unlocked reports" value={unlockedCount} tone="success" />
      <StatCell label="Locked reports" value={lockedCount} tone="bloom" />
    </div>
  );
}
