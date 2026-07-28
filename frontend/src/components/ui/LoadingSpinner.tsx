// LoadingSpinner UI primitive (TASK-4.7) — used by every async page/module.
export interface LoadingSpinnerProps {
  message?: string;
}

export function LoadingSpinner({ message }: LoadingSpinnerProps) {
  return (
    <div className="ui-spinner" role="status" aria-live="polite">
      <span className="ui-spinner__icon" aria-hidden="true" />
      <span>{message ?? "Loading..."}</span>
    </div>
  );
}
