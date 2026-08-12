// Single dashboard report list item (TASK-11.2): locked/unlocked badge,
// created date+time, and a primary CTA into `/reports/{id}`.
import Link from "next/link";
import type { ReportListItem as ReportListItemData } from "@/services/reportService";

export interface ReportListItemProps {
  report: ReportListItemData;
}

function formatCreatedAt(createdAt: string): { date: string; time: string } {
  const date = new Date(createdAt);
  return {
    date: date.toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
      day: "numeric",
    }),
    time: date.toLocaleTimeString("en-US", {
      hour: "numeric",
      minute: "2-digit",
    }),
  };
}

export function ReportListItem({ report }: ReportListItemProps) {
  const {
    id,
    is_unlocked: isUnlocked,
    created_at: createdAt,
    capture_model: captureModel,
    subject_name: subjectName,
  } = report;
  const { date, time } = formatCreatedAt(createdAt);
  const displayName = subjectName?.trim() || null;

  return (
    <li
      className={[
        "group/item relative flex items-center justify-between gap-lg p-lg pl-[1.35rem] rounded-lg border border-mist shadow-sm overflow-hidden transition duration-150",
        "bg-[linear-gradient(135deg,#ffffff_0%,color-mix(in_srgb,var(--color-mist)_28%,#fff)_100%)]",
        "hover:border-[color-mix(in_srgb,var(--color-bloom)_35%,var(--color-mist))] hover:shadow-md",
        "max-sm:flex-col max-sm:items-stretch max-sm:gap-md",
      ].join(" ")}
    >
      <span
        className={[
          "absolute inset-y-0 left-0 w-[3px]",
          isUnlocked ? "bg-success" : "bg-bloom",
        ].join(" ")}
        aria-hidden="true"
      />
      <div className="flex flex-col items-start gap-sm min-w-0">
        <span
          className={[
            "font-mono text-xs font-medium tracking-[0.06em] uppercase px-sm py-1 rounded-sm",
            isUnlocked
              ? "text-success bg-[color-mix(in_srgb,var(--color-success)_12%,var(--color-canvas))]"
              : "text-bloom bg-[color-mix(in_srgb,var(--color-bloom)_12%,var(--color-canvas))]",
          ].join(" ")}
        >
          {isUnlocked ? "Unlocked" : "Locked"}
        </span>
        {captureModel === "phase2" && (
          <span
            className="font-mono text-xs font-medium tracking-[0.06em] uppercase px-sm py-1 rounded-sm text-slate bg-[color-mix(in_srgb,var(--color-slate)_10%,var(--color-canvas))]"
            title="Seven-pose guided capture"
          >
            7-Pose
          </span>
        )}
        <div className="flex flex-col gap-0.5 min-w-0">
          <span className="text-ink text-lg font-[550] tracking-[-0.015em] leading-tight truncate max-w-full">
            {displayName ?? date}
          </span>
          <span className="text-sm text-slate tabular-nums">
            {displayName ? `${date} · ${time}` : time}
          </span>
        </div>
      </div>
      <Link
        href={`/reports/${id}`}
        className={[
          "group inline-flex items-center justify-center gap-sm rounded-full font-medium cursor-pointer transition duration-150 ease-in-out px-lg py-sm text-sm max-sm:w-full max-sm:justify-center",
          "focus-visible:outline focus-visible:outline-2 focus-visible:outline-bloom focus-visible:outline-offset-2",
          isUnlocked
            ? "border border-transparent bg-ink text-white hover:bg-[color-mix(in_srgb,var(--color-ink)_88%,#000)] hover:-translate-y-px"
            : "border border-transparent bg-bloom text-white hover:bg-bloom-hover hover:-translate-y-px hover:shadow-[0_8px_20px_rgba(193,104,63,0.28)]",
        ].join(" ")}
      >
        {isUnlocked ? "View report" : "Complete payment"}
        <span
          className="inline-block transition-transform duration-150 group-hover:translate-x-0.5"
          aria-hidden="true"
        >
          →
        </span>
      </Link>
    </li>
  );
}
