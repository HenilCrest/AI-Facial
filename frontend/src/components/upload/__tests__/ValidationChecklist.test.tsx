// Component tests for ValidationChecklist (TASK-7.9).
import { render, screen } from "@testing-library/react";
import { ValidationChecklist } from "../ValidationChecklist";

describe("ValidationChecklist", () => {
  it("shows lighting/angle guidance before a photo is checked", () => {
    render(<ValidationChecklist status="guidance" />);

    expect(screen.getByText(/good, even lighting/i)).toBeInTheDocument();
  });

  it("shows a checking state", () => {
    render(<ValidationChecklist status="checking" />);

    expect(screen.getByRole("status")).toHaveTextContent("Checking your photo...");
  });

  it("shows a success message when valid", () => {
    render(<ValidationChecklist status="valid" />);

    expect(screen.getByRole("status")).toHaveTextContent("Photo looks good.");
  });

  it("shows the specific rejection reason when rejected", () => {
    render(
      <ValidationChecklist status="rejected" rejectionReason="No face detected in the image." />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("No face detected in the image.");
  });

  it("falls back to a generic message when rejected without a reason", () => {
    render(<ValidationChecklist status="rejected" />);

    expect(screen.getByRole("alert")).toHaveTextContent("This photo could not be used");
  });
});
