import { render, screen } from "@testing-library/react";
import { OverallScoreCard } from "../OverallScoreCard";

it("renders the score, confidence, and interpretation when present", () => {
  render(<OverallScoreCard score={74} confidence="Medium" interpretation="Reflects overall harmony." />);
  expect(screen.getByText("74")).toBeInTheDocument();
  expect(screen.getByText(/Confidence: Medium/)).toBeInTheDocument();
  expect(screen.getByText("Reflects overall harmony.")).toBeInTheDocument();
});

it("renders nothing when no score is available and not locked (legacy/edge case)", () => {
  const { container } = render(<OverallScoreCard score={null} />);
  expect(container).toBeEmptyDOMElement();
});

it("renders a blurred locked placeholder without leaking any score value", () => {
  render(<OverallScoreCard score={91} confidence="High" locked />);
  expect(screen.queryByText("91")).not.toBeInTheDocument();
  expect(screen.getByText(/Unlock your full report/)).toBeInTheDocument();
});

it("never renders a percentage suffix on the score", () => {
  render(<OverallScoreCard score={74} confidence="Medium" />);
  expect(screen.queryByText(/74%/)).not.toBeInTheDocument();
});
