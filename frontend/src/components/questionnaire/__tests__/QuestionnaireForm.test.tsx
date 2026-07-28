// Component tests for QuestionnaireForm (TASK-6.9): show_if-gated branching,
// submit-on-completion, optional terminal questions, and the TASK-6.8
// acceptance criterion that a 422 error is surfaced clearly rather than a
// generic failure.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QuestionnaireForm } from "../QuestionnaireForm";
import { ApiError } from "@/services/apiClient";
import { questionnaireService } from "@/services/questionnaireService";
import type { QuestionnaireDefinition } from "@/services/questionnaireService";

const push = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

jest.mock("@/services/questionnaireService", () => ({
  questionnaireService: {
    getDefinition: jest.fn(),
    submitResponse: jest.fn(),
    getResponse: jest.fn(),
  },
}));

const mockedService = questionnaireService as jest.Mocked<typeof questionnaireService>;

// q_gate is a Yes/No question; q_gate_detail is only shown when q_gate="Yes"
// (mirrors, e.g., q_acne -> q_acne_severity). q_optional is a required=false
// terminal text question (mirrors q_additional_context).
const DEFINITION: QuestionnaireDefinition = {
  version: "2.0",
  questions: [
    {
      id: "q_gate",
      type: "single_select",
      text: "Do you have this concern?",
      options: ["Yes", "No"],
      next: { default: "q_gate_detail" },
      section: "Section A",
      required: true,
    },
    {
      id: "q_gate_detail",
      type: "single_select",
      text: "How severe is it?",
      options: ["Mild", "Severe"],
      next: { default: "q_areas" },
      section: "Section A",
      required: true,
      show_if: [{ kind: "equals", question: "q_gate", value: "Yes" }],
    },
    {
      id: "q_areas",
      type: "multi_select",
      text: "Which areas matter to you?",
      options: ["Jaw", "Nose"],
      next: { default: "q_optional" },
      section: "Section B",
      required: true,
    },
    {
      id: "q_optional",
      type: "text",
      text: "Anything else?",
      options: [],
      next: {},
      section: "Section B",
      required: false,
      max_length: 50,
    },
  ],
};

beforeEach(() => {
  jest.clearAllMocks();
  mockedService.getDefinition.mockResolvedValue(DEFINITION);
});

it("shows a loading state before the definition loads", () => {
  mockedService.getDefinition.mockReturnValue(new Promise(() => {}));

  render(<QuestionnaireForm />);

  expect(screen.getByRole("status")).toHaveTextContent("Loading questionnaire...");
});

it("renders the first question once the definition loads", async () => {
  render(<QuestionnaireForm />);

  expect(await screen.findByText("Do you have this concern?")).toBeInTheDocument();
});

it("skips the show_if-gated question when its condition is false", async () => {
  const user = userEvent.setup();
  render(<QuestionnaireForm />);
  await screen.findByText("Do you have this concern?");

  await user.click(screen.getByRole("button", { name: "No" }));
  await user.click(screen.getByRole("button", { name: "Continue" }));

  expect(await screen.findByText("Which areas matter to you?")).toBeInTheDocument();
});

it("shows the show_if-gated question when its condition is true", async () => {
  const user = userEvent.setup();
  render(<QuestionnaireForm />);
  await screen.findByText("Do you have this concern?");

  await user.click(screen.getByRole("button", { name: "Yes" }));
  await user.click(screen.getByRole("button", { name: "Continue" }));

  expect(await screen.findByText("How severe is it?")).toBeInTheDocument();
});

it("allows submitting an optional terminal question unanswered", async () => {
  const user = userEvent.setup();
  mockedService.submitResponse.mockResolvedValue({
    id: "resp-1",
    completed_at: "2026-07-28T00:00:00Z",
    created_at: "2026-07-28T00:00:00Z",
  });
  render(<QuestionnaireForm />);
  await screen.findByText("Do you have this concern?");

  await user.click(screen.getByRole("button", { name: "No" }));
  await user.click(screen.getByRole("button", { name: "Continue" }));
  await screen.findByText("Which areas matter to you?");
  await user.click(screen.getByRole("button", { name: "Jaw" }));
  await user.click(screen.getByRole("button", { name: "Continue" }));
  await screen.findByText("Anything else?");

  const submitButton = screen.getByRole("button", { name: "Submit" });
  expect(submitButton).toBeEnabled();
  await user.click(submitButton);

  await waitFor(() => {
    expect(mockedService.submitResponse).toHaveBeenCalledWith(
      { q_gate: "No", q_areas: ["Jaw"] },
      true,
    );
  });
  await waitFor(() => expect(push).toHaveBeenCalledWith("/upload?responseId=resp-1"));
});

it("surfaces a 422 error clearly and returns to the offending question", async () => {
  const user = userEvent.setup();
  mockedService.submitResponse.mockRejectedValue(
    new ApiError("Please answer every question on your path.", 422, [
      { field: "q_gate_detail", code: "QUESTION_NOT_ANSWERED" },
    ]),
  );
  render(<QuestionnaireForm />);
  await screen.findByText("Do you have this concern?");

  await user.click(screen.getByRole("button", { name: "No" }));
  await user.click(screen.getByRole("button", { name: "Continue" }));
  await screen.findByText("Which areas matter to you?");
  await user.click(screen.getByRole("button", { name: "Jaw" }));
  await user.click(screen.getByRole("button", { name: "Continue" }));
  await screen.findByText("Anything else?");
  await user.click(screen.getByRole("button", { name: "Submit" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Please answer every question on your path.",
  );
  expect(screen.getByText("How severe is it?")).toBeInTheDocument();
});

it("shows a retryable error state when the definition fails to load", async () => {
  mockedService.getDefinition.mockReset();
  mockedService.getDefinition.mockRejectedValueOnce(new ApiError("Server error.", 500));
  mockedService.getDefinition.mockResolvedValueOnce(DEFINITION);
  render(<QuestionnaireForm />);

  expect(await screen.findByRole("alert")).toHaveTextContent("Server error.");

  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "Try again" }));

  expect(await screen.findByText("Do you have this concern?")).toBeInTheDocument();
});
