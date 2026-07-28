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
    <div className="ui-progress">
      {(label || showPercentage) && (
        <div className="ui-progress__label">
          <span>{label}</span>
          {showPercentage && <span className="ui-progress__value">{percentage}%</span>}
        </div>
      )}
      <div
        className="ui-progress__track"
        role="progressbar"
        aria-valuenow={clamped}
        aria-valuemin={0}
        aria-valuemax={max}
      >
        <div className="ui-progress__fill" style={{ width: `${percentage}%` }} />
      </div>
    </div>
  );
}
