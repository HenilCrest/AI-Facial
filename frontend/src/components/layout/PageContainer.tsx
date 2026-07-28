// Shared page container layout component (TASK-4.6).
import type { ReactNode } from "react";

export interface PageContainerProps {
  children: ReactNode;
}

export function PageContainer({ children }: PageContainerProps) {
  return <main className="page-container">{children}</main>;
}
