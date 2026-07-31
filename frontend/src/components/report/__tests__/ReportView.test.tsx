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
    },
  };
});

beforeEach(() => {
  jest.clearAllMocks();
  (reportService.downloadReport as jest.Mock).mockReturnValue(new Promise(() => {}));
  (reportService.getReportPhoto as jest.Mock).mockReturnValue(new Promise(() => {}));
  (reportService.getFeaturePhoto as jest.Mock).mockReturnValue(new Promise(() => {}));
  (paymentService.createCheckout as jest.Mock).mockReturnValue(new Promise(() => {}));
});

it("shows the unlock prompt and a checkout CTA when locked", () => {
  render(
    <ReportView report={{ id: "analysis-1", is_unlocked: false, analysis_content: null }} />,
  );

  expect(screen.getByText(/ready to unlock/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Unlock your full report" })).toBeInTheDocument();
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
