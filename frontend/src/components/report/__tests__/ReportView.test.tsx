// Component tests for ReportView (TASK-10.9): the locked-state unlock
// prompt vs. the unlocked full report render (§8.12's `is_unlocked` split).
import { render, screen, waitFor } from "@/test-utils";
import { ReportView } from "../ReportView";
import { paymentService } from "@/services/paymentService";
import { reportService } from "@/services/reportService";

jest.mock("@/services/paymentService", () => ({
  paymentService: {
    createCheckout: jest.fn(),
    getStatus: jest.fn(),
  },
}));

jest.mock("@/services/reportService", () => {
  const actual = jest.requireActual("@/services/reportService");
  return {
    ...actual,
    reportService: {
      getReport: jest.fn(),
      downloadReport: jest.fn(),
      getReportPhoto: jest.fn(),
      getFeaturePhoto: jest.fn(),
      getBeforeAfter: jest.fn(),
    },
  };
});

beforeEach(() => {
  jest.clearAllMocks();
  (reportService.downloadReport as jest.Mock).mockReturnValue(new Promise(() => {}));
  (reportService.getReportPhoto as jest.Mock).mockReturnValue(new Promise(() => {}));
  (reportService.getFeaturePhoto as jest.Mock).mockReturnValue(new Promise(() => {}));
  (reportService.getBeforeAfter as jest.Mock).mockReturnValue(new Promise(() => {}));
  (paymentService.createCheckout as jest.Mock).mockReturnValue(new Promise(() => {}));
});

it("shows the unlock prompt and a checkout CTA when locked", () => {
  render(
    <ReportView report={{ id: "analysis-1", is_unlocked: false, analysis_content: null }} />,
  );

  expect(screen.getByText(/ready to unlock/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Unlock your full report" })).toBeInTheDocument();
});

it("shows a preparing loader when unlocked but analysis content is not ready yet", () => {
  render(
    <ReportView report={{ id: "analysis-1", is_unlocked: true, analysis_content: null }} />,
  );

  expect(screen.getByText(/preparing your report/i)).toBeInTheDocument();
  expect(screen.queryByText(/ready to unlock/i)).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Unlock your full report" })).not.toBeInTheDocument();
});

it("renders every feature area present in analysis_content when unlocked", () => {
  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        schema_version: "1.0",
        analysis_content: {
          hair: { summary: "Hair summary." },
          skin: { summary: "Skin summary." },
        },
      }}
    />,
  );

  expect(screen.getByText("Hair")).toBeInTheDocument();
  expect(screen.getByText("Hair summary.")).toBeInTheDocument();
  expect(screen.getByText("Skin")).toBeInTheDocument();
  expect(screen.getByText("Skin summary.")).toBeInTheDocument();
});

it("does not render a feature area missing from analysis_content", () => {
  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        analysis_content: { hair: { summary: "Hair summary." } },
      }}
    />,
  );

  expect(screen.getByText("Hair")).toBeInTheDocument();
  expect(screen.queryByText("Skin")).not.toBeInTheDocument();
});

it("renders the download action when unlocked", () => {
  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        analysis_content: { hair: { summary: "x" } },
      }}
    />,
  );

  expect(screen.getByRole("button", { name: "Download PDF" })).toBeInTheDocument();
});

it("shows the uploaded photo once it loads, and the unlocked date", async () => {
  (reportService.getReportPhoto as jest.Mock).mockResolvedValue(new Blob(["fake-jpeg"]));
  URL.createObjectURL = jest.fn(() => "blob:mock-photo-url");
  URL.revokeObjectURL = jest.fn();

  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        unlocked_at: "2026-07-29T10:25:00Z",
        analysis_content: { hair: { summary: "x" } },
      }}
    />,
  );

  await waitFor(() =>
    expect(screen.getByAltText("Your uploaded photo")).toHaveAttribute(
      "src",
      "blob:mock-photo-url",
    ),
  );
  // Locale-agnostic: `toLocaleDateString` orders day/month differently across
  // environments (e.g. "July 29, 2026" vs. "29 July 2026").
  expect(screen.getByText(/unlocked/i)).toHaveTextContent(/2026/);
  expect(screen.getByText(/unlocked/i)).toHaveTextContent(/july/i);
  expect(screen.getByText(/unlocked/i)).toHaveTextContent(/29/);
});

it("requests each rendered feature area's crop by its own key", async () => {
  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        analysis_content: {
          hair: { summary: "Hair summary." },
          skin: { summary: "Skin summary." },
        },
      }}
    />,
  );

  await waitFor(() =>
    expect(reportService.getFeaturePhoto).toHaveBeenCalledWith("analysis-1", "hair"),
  );
  expect(reportService.getFeaturePhoto).toHaveBeenCalledWith("analysis-1", "skin");
});

it("renders phase 2 sections (cover, overall score, chart, pose gallery, closing summary) when scoring/visual_evidence are present", () => {
  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        capture_model: "phase2",
        analysis_content: { hair: { summary: "Hair summary." } },
        scoring: {
          overall_score: 74,
          overall_confidence: "Medium",
          overall_score_contributing_features: ["hair"],
          feature_scores: {
            hair: { scoring_status: "scorable_with_score", score: 81, confidence: "High" },
          },
        },
        visual_evidence: {
          poses: {
            FRONT_FACE: { asset_id: "p1", url: "https://example.com/p1.jpg", expires_at: "2026-08-06T00:00:00Z" },
          },
          derived: [],
        },
        closing_summary: { key_takeaways: "Overall balanced." },
      }}
    />,
  );

  expect(screen.getByText("Overall score")).toBeInTheDocument();
  expect(screen.getByText("74")).toBeInTheDocument();
  expect(screen.getByText("Your photo evidence")).toBeInTheDocument();
  expect(screen.getByText("Front Face")).toBeInTheDocument();
  expect(screen.getByText("Closing Summary")).toBeInTheDocument();
  expect(screen.getByText("Overall balanced.")).toBeInTheDocument();
  expect(screen.getByText("Understanding your report")).toBeInTheDocument();
});

it("does not render any phase 2 section for a legacy report (no scoring/visual_evidence/capture_model)", () => {
  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        analysis_content: { hair: { summary: "Hair summary." } },
      }}
    />,
  );

  expect(screen.queryByText("Overall score")).not.toBeInTheDocument();
  expect(screen.queryByText("Your photo evidence")).not.toBeInTheDocument();
  expect(screen.queryByText("Closing Summary")).not.toBeInTheDocument();
  expect(screen.queryByText("Understanding your report")).not.toBeInTheDocument();
});

it("fetches Before/After status for an unlocked phase 2 report", async () => {
  (reportService.getBeforeAfter as jest.Mock).mockResolvedValue({
    before_after: {
      hair: {
        status: "generated",
        before: { asset_id: "p1", url: "https://example.com/before.jpg", expires_at: "x" },
        after: {
          asset_id: "ba1",
          url: "https://example.com/after.jpg",
          expires_at: "x",
          label: "AI-generated / simulated",
        },
      },
    },
  });

  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        capture_model: "phase2",
        analysis_content: { hair: { summary: "Hair summary." } },
      }}
    />,
  );

  await waitFor(() => expect(reportService.getBeforeAfter).toHaveBeenCalledWith("analysis-1"));
  await waitFor(() =>
    expect(screen.getByAltText("Original photo (Before)")).toBeInTheDocument(),
  );
});

it("does not fetch Before/After for a locked report", () => {
  render(<ReportView report={{ id: "analysis-1", is_unlocked: false, analysis_content: null }} />);

  expect(reportService.getBeforeAfter).not.toHaveBeenCalled();
});

it("does not fetch Before/After for a legacy (non-phase-2) report", () => {
  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        analysis_content: { hair: { summary: "Hair summary." } },
      }}
    />,
  );

  expect(reportService.getBeforeAfter).not.toHaveBeenCalled();
});

it("still renders the full report if the photo fails to load", async () => {
  (reportService.getReportPhoto as jest.Mock).mockRejectedValue(new Error("not found"));

  render(
    <ReportView
      report={{
        id: "analysis-1",
        is_unlocked: true,
        analysis_content: { hair: { summary: "Hair summary." } },
      }}
    />,
  );

  await waitFor(() => expect(reportService.getReportPhoto).toHaveBeenCalledWith("analysis-1"));
  expect(screen.getByText("Hair summary.")).toBeInTheDocument();
  expect(screen.queryByAltText("Your uploaded photo")).not.toBeInTheDocument();
});
