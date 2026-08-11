import { render, screen } from "@testing-library/react";
import { ClosingSummary } from "../ClosingSummary";

it("renders nothing when no closing summary content is present", () => {
  const { container } = render(<ClosingSummary />);
  expect(container).toBeEmptyDOMElement();
});

it("renders exactly the four fixed categories with content, unchanged names", () => {
  render(
    <ClosingSummary
      content={{
        key_takeaways: "Balanced proportions overall.",
        strengths: ["Clear skin", "Symmetrical jaw"],
        areas_for_improvement: "Brow shaping could help.",
        next_steps: ["Consider a follow-up in 6 months."],
      }}
    />,
  );

  expect(screen.getByText("Key Takeaways")).toBeInTheDocument();
  expect(screen.getByText("Strengths")).toBeInTheDocument();
  expect(screen.getByText("Areas for Improvement")).toBeInTheDocument();
  expect(screen.getByText("Next Steps")).toBeInTheDocument();
  expect(screen.getByText("Balanced proportions overall.")).toBeInTheDocument();
  expect(screen.getByText("Clear skin")).toBeInTheDocument();
});

it("omits a category heading that has no content, rather than showing it empty", () => {
  render(<ClosingSummary content={{ key_takeaways: "Only this one." }} />);
  expect(screen.getByText("Key Takeaways")).toBeInTheDocument();
  expect(screen.queryByText("Strengths")).not.toBeInTheDocument();
  expect(screen.queryByText("Next Steps")).not.toBeInTheDocument();
});
