// Component tests for FeatureSection (TASK-10.9): renders whatever optional
// fields are present in a feature's content, degrading gracefully when only
// `summary` exists (today's actual AI pipeline output).
import { render, screen } from "@testing-library/react";
import { FeatureSection } from "../FeatureSection";

it("renders the feature name and summary when only summary is present", () => {
  render(<FeatureSection name="Hair" content={{ summary: "Good density overall." }} />);

  expect(screen.getByText("Hair")).toBeInTheDocument();
  expect(screen.getByText("Good density overall.")).toBeInTheDocument();
});

it("prefers observations over summary when both are present", () => {
  render(
    <FeatureSection
      name="Skin"
      content={{ summary: "fallback text", observations: "Even tone with minor pores." }}
    />,
  );

  expect(screen.getByText("Even tone with minor pores.")).toBeInTheDocument();
  expect(screen.queryByText("fallback text")).not.toBeInTheDocument();
});

it("renders the score when present", () => {
  render(<FeatureSection name="Jaw" content={{ summary: "x", score: 8 }} />);

  expect(screen.getByText("8")).toBeInTheDocument();
});

it("does not render a score element when absent", () => {
  const { container } = render(<FeatureSection name="Jaw" content={{ summary: "x" }} />);

  expect(container.querySelector(".feature-section__score")).not.toBeInTheDocument();
});

it("renders recommendations as a list whether given a string or an array", () => {
  const { rerender } = render(
    <FeatureSection name="Skin" content={{ summary: "x", recommendations: "Use SPF daily." }} />,
  );
  expect(screen.getByText("Use SPF daily.")).toBeInTheDocument();

  rerender(
    <FeatureSection
      name="Skin"
      content={{ summary: "x", recommendations: ["Use SPF daily.", "Moisturize nightly."] }}
    />,
  );
  expect(screen.getByText("Use SPF daily.")).toBeInTheDocument();
  expect(screen.getByText("Moisturize nightly.")).toBeInTheDocument();
});

it("omits optional group headings that have no data", () => {
  render(<FeatureSection name="Ears" content={{ summary: "x" }} />);

  expect(screen.queryByText("Strengths")).not.toBeInTheDocument();
  expect(screen.queryByText("Areas of Note")).not.toBeInTheDocument();
  expect(screen.queryByText("Recommendations")).not.toBeInTheDocument();
});
