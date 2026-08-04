// Shared page container layout component (TASK-4.6).
import type { ReactNode } from "react";

export interface PageContainerProps {
  children: ReactNode;
}

export function PageContainer({ children }: PageContainerProps) {
  return <main className="flex-1 flex flex-col w-full max-w-full overflow-x-clip">{children}</main>;
}
