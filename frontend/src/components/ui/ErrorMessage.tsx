// ErrorMessage UI primitive (TASK-4.7) — used by every async page/module.
// `mt-md first:mt-0` keeps inline alerts clear of the control above them
// (e.g. Unlock / Download) without adding orphan top space when the alert
// is the first child of its parent.
import { Button } from "./Button";

export interface ErrorMessageProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorMessage({ message, onRetry }: ErrorMessageProps) {
  return (
    <div
      className="flex flex-col items-start gap-sm mt-md first:mt-0 w-full p-md border border-danger rounded-md bg-[color-mix(in_srgb,var(--color-danger)_6%,var(--color-canvas))] text-danger"
      role="alert"
    >
      <span>{message}</span>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}
