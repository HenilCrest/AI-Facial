// Shared auth gate for every protected App Router segment (questionnaire,
// upload, analysis, dashboard, reports). Individual pages no longer wrap
// themselves — this layout is the single RequireAuth boundary.
import { RequireAuth } from "@/components/layout/RequireAuth";

export default function ProtectedLayout({ children }: { children: React.ReactNode }) {
  return <RequireAuth>{children}</RequireAuth>;
}
