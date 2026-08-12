import { render, screen } from "@testing-library/react";
import { DerivedEvidence } from "../DerivedEvidence";

it("renders nothing when there are no derived assets", () => {
  const { container } = render(<DerivedEvidence assets={[]} />);
  expect(container).toBeEmptyDOMElement();
});

it("renders nothing when assets is undefined", () => {
  const { container } = render(<DerivedEvidence />);
  expect(container).toBeEmptyDOMElement();
});

it("renders a crop and an annotation, each captioned with its source pose", () => {
  render(
    <DerivedEvidence
      assets={[
        {
          asset_id: "d1",
          feature: "jaw",
          asset_type: "crop",
          source_pose: "LEFT_PROFILE",
          url: "https://example.com/d1.jpg",
          expires_at: "2026-08-06T00:00:00Z",
        },
        {
          asset_id: "d2",
          feature: "eyes",
          asset_type: "annotation",
          source_pose: "FRONT_FACE",
          url: "https://example.com/d2.jpg",
          expires_at: "2026-08-06T00:00:00Z",
        },
      ]}
    />,
  );

  expect(screen.getByText("Analysis Crop")).toBeInTheDocument();
  expect(screen.getByText("Analysis Annotation")).toBeInTheDocument();
  expect(screen.getByText(/From: Left Profile/)).toBeInTheDocument();
  expect(screen.getByText(/From: Front Face/)).toBeInTheDocument();
});

it("explains the annotation overlay's markers, only for annotation-type assets", () => {
  render(
    <DerivedEvidence
      assets={[
        {
          asset_id: "d1",
          feature: "jaw",
          asset_type: "crop",
          source_pose: "LEFT_PROFILE",
          url: "https://example.com/d1.jpg",
          expires_at: "2026-08-06T00:00:00Z",
        },
        {
          asset_id: "d2",
          feature: "eyes",
          asset_type: "annotation",
          source_pose: "FRONT_FACE",
          url: "https://example.com/d2.jpg",
          expires_at: "2026-08-06T00:00:00Z",
        },
      ]}
    />,
  );

  // Only one legend line total — the crop asset doesn't get one.
  expect(screen.getAllByText(/marks a measurement point/i)).toHaveLength(1);
});
