// Inline status banner for success / info / warning callouts that mirror
// `ErrorMessage`'s bordered alert treatment without the retry affordance.
import type { ReactNode } from "react";

export type StatusBannerTone = "success" | "info" | "warning";

export interface StatusBannerProps {
  tone?: StatusBannerTone;
  title?: string;
  children: ReactNode;
}

const TONE_CLASSES: Record<StatusBannerTone, string> = {
  success:
    "border-[color-mix(in_srgb,var(--color-success)_45%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-success)_10%,var(--color-canvas))] text-success",
  info: "border-[color-mix(in_srgb,var(--color-slate)_35%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-mist)_55%,var(--color-canvas))] text-ink",
  warning:
    "border-[color-mix(in_srgb,var(--color-bloom)_45%,var(--color-mist))] bg-[color-mix(in_srgb,var(--color-bloom)_10%,var(--color-canvas))] text-bloom",
};

export function StatusBanner({ tone = "info", title, children }: StatusBannerProps) {
  return (
    <div
      className={[
        "flex flex-col items-start gap-xs w-full p-md rounded-md border text-sm leading-[1.5]",
        TONE_CLASSES[tone],
      ].join(" ")}
      role="status"
    >
      {title ? <p className="m-0 font-semibold text-inherit">{title}</p> : null}
      <div className="m-0 text-inherit [&_p]:m-0 [&_ul]:m-0 [&_ul]:pl-lg">{children}</div>
    </div>
  );
}
