// LoadingSpinner UI primitive (TASK-4.7) — used by every async page/module.
export interface LoadingSpinnerProps {
  message?: string;
  /** Vertical, centered, larger-icon presentation for full-page/section waiting states
   * (auth gate, payment confirm, report generation) — as opposed to the default compact
   * inline presentation used next to form controls. */
  stacked?: boolean;
}

export function LoadingSpinner({ message, stacked = false }: LoadingSpinnerProps) {
  return (
    <div
      className={
        stacked
          ? "flex flex-col items-center gap-md text-center text-md text-slate"
          : "inline-flex items-center gap-sm text-slate justify-center"
      }
      role="status"
      aria-live="polite"
    >
      <span
        className={
          stacked
            ? "w-9 h-9 rounded-full border-2 border-mist border-t-bloom animate-[spin_0.7s_linear_infinite]"
            : "w-5 h-5 rounded-full border-2 border-mist border-t-bloom animate-[spin_0.7s_linear_infinite]"
        }
        aria-hidden="true"
      />
      <span>{message ?? "Loading..."}</span>
    </div>
  );
}
