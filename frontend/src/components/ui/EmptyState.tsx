// EmptyState UI primitive (TASK-4.7) — used by list/collection views (e.g. dashboard).
import type { ReactNode } from "react";

export interface EmptyStateProps {
  message: string;
  action?: ReactNode;
}

export function EmptyState({ message, action }: EmptyStateProps) {
  return (
    <div className="ui-empty-state">
      <p>{message}</p>
      {action}
    </div>
  );
}
