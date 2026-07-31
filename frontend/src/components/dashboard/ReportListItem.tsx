// Single dashboard report list item component (TASK-11.2): renders one
// entry from `GET /api/v1/reports` (§8.11) with a locked/unlocked badge
// and a link into `/reports/{id}` — that route already handles both the
// locked "complete payment" state (§8.12 locked response, `ReportView`'s
// `CheckoutButton` prompt) and the unlocked full report/download, so the
// dashboard doesn't need its own separate checkout or download logic.
import Link from "next/link";
import type { ReportListItem as ReportListItemData } from "@/services/reportService";

export interface ReportListItemProps {
  report: ReportListItemData;
}

function formatCreatedAt(createdAt: string): string {
  return new Date(createdAt).toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

export function ReportListItem({ report }: ReportListItemProps) {
  const { id, is_unlocked: isUnlocked, created_at: createdAt } = report;

  return (
    <li className="dashboard-item">
      <div className="dashboard-item__meta">
        <span
          className={`dashboard-item__badge ${
            isUnlocked ? "dashboard-item__badge--unlocked" : "dashboard-item__badge--locked"
          }`}
        >
          {isUnlocked ? "Unlocked" : "Locked"}
        </span>
        <span className="dashboard-item__date">{formatCreatedAt(createdAt)}</span>
      </div>
      <Link href={`/reports/${id}`} className="ui-button ui-button--secondary ui-button--sm">
        {isUnlocked ? "View report" : "Complete payment"}
      </Link>
    </li>
  );
}
