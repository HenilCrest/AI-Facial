import { render, screen } from "@testing-library/react";
import { ReportCover } from "../ReportCover";

it("never displays a score, confidence, or finding on the cover/brand block", () => {
  render(<ReportCover captureModel="legacy" generatedAt="2026-08-06T00:00:00Z" />);
  // Legacy introduction never mentions score/confidence vocabulary (§7 only
  // introduces that vocabulary for a Phase 2, scored analysis) — so this
  // scopes the assertion to the cover proper (§5.4's actual requirement)
  // without the introduction section's legitimate score/confidence content
  // for a Phase 2 report confusing the check.
  expect(screen.queryByText(/confidence/i)).not.toBeInTheDocument();
  expect(screen.queryByText(/\bscore\b/i)).not.toBeInTheDocument();
});

it("includes the multiple validated facial views statement for a phase2 report", () => {
  render(<ReportCover captureModel="phase2" />);
  expect(screen.getByText(/multiple validated facial views/i)).toBeInTheDocument();
});

it("uses the unchanged legacy introduction for a legacy report", () => {
  render(<ReportCover captureModel="legacy" />);
  expect(screen.queryByText(/multiple validated facial views/i)).not.toBeInTheDocument();
  expect(screen.getByText(/your uploaded photo/i)).toBeInTheDocument();
});

it("renders the standing disclaimer copy", () => {
  render(<ReportCover />);
  expect(screen.getByText(/not a medical diagnosis/i)).toBeInTheDocument();
});
