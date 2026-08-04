// DashboardStats unit tests: total / unlocked / locked summary strip.
import { render, screen } from "@/test-utils";
import { DashboardStats } from "../DashboardStats";

it("renders total, unlocked, and locked counts", () => {
  render(<DashboardStats total={5} unlockedCount={3} lockedCount={2} />);

  expect(screen.getByLabelText("Report summary")).toBeInTheDocument();
  expect(screen.getByText("Total reports")).toBeInTheDocument();
  expect(screen.getByText("Unlocked reports")).toBeInTheDocument();
  expect(screen.getByText("Locked reports")).toBeInTheDocument();
  expect(screen.getByText("5")).toBeInTheDocument();
  expect(screen.getByText("3")).toBeInTheDocument();
  expect(screen.getByText("2")).toBeInTheDocument();
});
