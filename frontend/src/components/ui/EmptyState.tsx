// EmptyState UI primitive (TASK-4.7) — used by list/collection views (e.g. dashboard).
import type { ReactNode } from "react";

export interface EmptyStateProps {
  message: string;
  action?: ReactNode;
}

export function EmptyState({ message, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center gap-sm text-center px-md py-xl text-slate">
      <p>{message}</p>
      {action}
    </div>
  );
}
