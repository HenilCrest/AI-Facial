// User dashboard route (TASK-11.2): a basic, user-facing list of past
// reports (`ARCHITECTURE.md` §4.9) — deliberately not a full admin/internal
// data dashboard (`PROJECT_OVERVIEW.md` §14 Assumptions).
import { ReportList } from "@/components/dashboard/ReportList";

export default function DashboardPage() {
  return (
    <section className="section">
      <div className="section__inner">
        <span className="eyebrow section__eyebrow">Dashboard</span>
        <h1 className="section__heading">Your reports</h1>
        <ReportList />
      </div>
    </section>
  );
}
