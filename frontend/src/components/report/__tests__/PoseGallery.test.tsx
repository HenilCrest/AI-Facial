import { render, screen } from "@testing-library/react";
import { PoseGallery } from "../PoseGallery";

const asset = (id: string) => ({ asset_id: id, url: `https://example.com/${id}.jpg`, expires_at: "2026-08-06T00:00:00Z" });

it("renders all seven poses with captions naming each pose, labelled as original photos", () => {
  render(
    <PoseGallery
      poses={{
        FRONT_FACE: asset("p1"),
        LEFT_PROFILE: asset("p2"),
        RIGHT_PROFILE: asset("p3"),
        LEFT_45: asset("p4"),
        RIGHT_45: asset("p5"),
        SMILE: asset("p6"),
        TOP_OF_HEAD: asset("p7"),
      }}
    />,
  );

  for (const label of ["Front Face", "Left Profile", "Right Profile", "Left 45°", "Right 45°", "Smile", "Top of Head"]) {
    expect(screen.getByText(label)).toBeInTheDocument();
  }
  expect(screen.getAllByText("Original Photo")).toHaveLength(7);
});

it("omits a tile for a pose missing from the poses map, without erroring", () => {
  render(<PoseGallery poses={{ FRONT_FACE: asset("p1") }} />);
  expect(screen.getByText("Front Face")).toBeInTheDocument();
  expect(screen.queryByText("Left Profile")).not.toBeInTheDocument();
});

it("renders nothing when no poses are available", () => {
  const { container } = render(<PoseGallery />);
  expect(container).toBeEmptyDOMElement();
});
