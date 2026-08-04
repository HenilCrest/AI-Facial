// Component tests for ReportListItem (TASK-11.2): locked vs. unlocked
// badge/label and the link into `/reports/{id}`.
import { render, screen } from "@/test-utils";
import { ReportListItem } from "../ReportListItem";

it("shows an unlocked badge and a 'View report' link when unlocked", () => {
  render(
    <ReportListItem
      report={{
        id: "analysis-1",
        status: "completed",
        is_unlocked: true,
        created_at: "2026-07-27T10:17:00Z",
      }}
    />,
  );

  expect(screen.getByText("Unlocked")).toBeInTheDocument();
  expect(screen.getByText(/July 27, 2026/)).toBeInTheDocument();
  // Time is locale-dependent; assert an AM/PM clock fragment is present.
  expect(screen.getByText(/\d{1,2}:\d{2}\s?(AM|PM)/i)).toBeInTheDocument();
  const link = screen.getByRole("link", { name: /View report/i });
  expect(link).toHaveAttribute("href", "/reports/analysis-1");
});

it("shows a locked badge and a 'Complete payment' link when locked", () => {
  render(
    <ReportListItem
      report={{
        id: "analysis-2",
        status: "completed",
        is_unlocked: false,
        created_at: "2026-07-20T09:00:00Z",
      }}
    />,
  );

  expect(screen.getByText("Locked")).toBeInTheDocument();
  const link = screen.getByRole("link", { name: /Complete payment/i });
  expect(link).toHaveAttribute("href", "/reports/analysis-2");
});
