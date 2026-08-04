// ProgressBar UI primitive (TASK-4.3) — prop-driven, no business logic or API calls.
export interface ProgressBarProps {
  value: number;
  max?: number;
  label?: string;
  showPercentage?: boolean;
}

export function ProgressBar({ value, max = 100, label, showPercentage = false }: ProgressBarProps) {
  const clamped = Math.min(Math.max(value, 0), max);
  const percentage = max > 0 ? Math.round((clamped / max) * 100) : 0;

  return (
    <div className="flex flex-col gap-xs w-full">
      {(label || showPercentage) && (
        <div className="flex justify-between text-sm text-slate">
          <span>{label}</span>
          {showPercentage && <span className="font-mono tabular-nums">{percentage}%</span>}
        </div>
      )}
      <div
        className="w-full h-1.5 rounded-full bg-mist overflow-hidden"
        role="progressbar"
        aria-valuenow={clamped}
        aria-valuemin={0}
        aria-valuemax={max}
      >
        <div
          className="h-full rounded-full bg-bloom transition-[width] duration-200 ease-in-out"
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}
