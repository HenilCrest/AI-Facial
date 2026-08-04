// Component tests for ValidationChecklist (TASK-7.9).
import { render, screen } from "@testing-library/react";
import { ValidationChecklist } from "../ValidationChecklist";

describe("ValidationChecklist", () => {
  it("shows Qoves-style lighting/angle/framing guidance before a photo is checked", () => {
    render(<ValidationChecklist status="guidance" />);

    expect(screen.getByLabelText("Photo guidelines")).toBeInTheDocument();
    expect(screen.getByText(/even, soft lighting/i)).toBeInTheDocument();
    expect(screen.getByText(/face the camera straight on/i)).toBeInTheDocument();
    expect(screen.getByText(/neutral expression/i)).toBeInTheDocument();
    expect(screen.getByText(/arm’s length from the camera/i)).toBeInTheDocument();
  });

  it("shows a checking state while keeping the guidelines visible", () => {
    render(<ValidationChecklist status="checking" />);

    expect(screen.getByRole("status")).toHaveTextContent(/checking your photo/i);
    expect(screen.getByText(/full face fills the frame/i)).toBeInTheDocument();
  });

  it("shows a success message when valid", () => {
    render(<ValidationChecklist status="valid" />);

    expect(screen.getByRole("status")).toHaveTextContent(/photo looks good/i);
  });

  it("marks individual guideline results from the server", () => {
    render(
      <ValidationChecklist
        status="rejected"
        rejectionReason="No face detected in the uploaded image."
        checks={[
          { id: "facing", passed: false, message: "No face detected in the uploaded image." },
          { id: "lighting", passed: true },
          { id: "framing", passed: false, message: "Keep your full face in frame." },
          { id: "clear", passed: false, message: "No face detected in the uploaded image." },
          { id: "expression", passed: false, message: "No face detected in the uploaded image." },
          { id: "distance", passed: false, message: "No face detected in the uploaded image." },
        ]}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("No face detected in the uploaded image.");
    expect(screen.getByText("Keep your full face in frame.")).toBeInTheDocument();
  });

  it("falls back to a generic message when rejected without a reason", () => {
    render(<ValidationChecklist status="rejected" />);

    expect(screen.getByRole("alert")).toHaveTextContent(/try another photo/i);
  });
});
