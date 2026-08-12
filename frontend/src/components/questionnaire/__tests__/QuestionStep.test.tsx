// Component tests for QuestionStep (TASK-6.9).
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QuestionStep } from "../QuestionStep";
import type { QuestionDefinition } from "@/services/questionnaireService";

const SINGLE_SELECT_QUESTION: QuestionDefinition = {
  id: "q_skin_type",
  type: "single_select",
  text: "How would you describe your skin type?",
  options: ["Oily", "Dry", "Combination"],
  next: { default: "q_acne" },
  section: "Skin",
  required: true,
};

const MULTI_SELECT_QUESTION: QuestionDefinition = {
  id: "q_lifestyle_habits",
  type: "multi_select",
  text: "Do any of these apply to you?",
  options: ["Smoker", "High sun exposure"],
  next: { default: "q_sleep_quality" },
  section: "Lifestyle",
  required: true,
};

const CAPPED_MULTI_SELECT_QUESTION: QuestionDefinition = {
  id: "q_concern_areas",
  type: "multi_select",
  text: "Which areas concern you most?",
  options: ["Hair", "Brows", "Eyes"],
  next: { default: "q_concern_detail_1" },
  section: "Your Goals",
  required: true,
  max_selections: 2,
};

const TEXT_QUESTION: QuestionDefinition = {
  id: "q_additional_context",
  type: "text",
  text: "Anything else you'd like the analysis to take into account?",
  options: [],
  next: {},
  section: "History & Additional Context",
  required: false,
  max_length: 10,
};

describe("QuestionStep (single_select)", () => {
  it("calls onChange with the clicked option", async () => {
    const user = userEvent.setup();
    const onChange = jest.fn();
    render(<QuestionStep question={SINGLE_SELECT_QUESTION} value={undefined} onChange={onChange} />);

    await user.click(screen.getByRole("button", { name: "Dry" }));

    expect(onChange).toHaveBeenCalledWith("Dry");
  });

  it("marks only the current value as selected", () => {
    render(<QuestionStep question={SINGLE_SELECT_QUESTION} value="Dry" onChange={jest.fn()} />);

    expect(screen.getByRole("button", { name: "Dry" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Oily" })).toHaveAttribute("aria-pressed", "false");
  });
});

describe("QuestionStep (multi_select)", () => {
  it("adds an option to the array when clicked and it wasn't selected", async () => {
    const user = userEvent.setup();
    const onChange = jest.fn();
    render(
      <QuestionStep question={MULTI_SELECT_QUESTION} value={["Smoker"]} onChange={onChange} />,
    );

    await user.click(screen.getByRole("button", { name: "High sun exposure" }));

    expect(onChange).toHaveBeenCalledWith(["Smoker", "High sun exposure"]);
  });

  it("removes an option from the array when clicked and it was already selected", async () => {
    const user = userEvent.setup();
    const onChange = jest.fn();
    render(
      <QuestionStep
        question={MULTI_SELECT_QUESTION}
        value={["Smoker", "High sun exposure"]}
        onChange={onChange}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Smoker" }));

    expect(onChange).toHaveBeenCalledWith(["High sun exposure"]);
  });

  it("disables unselected options once max_selections is reached, but not selected ones", () => {
    render(
      <QuestionStep
        question={CAPPED_MULTI_SELECT_QUESTION}
        value={["Hair", "Brows"]}
        onChange={jest.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Eyes" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Hair" })).toBeEnabled();
  });

  it("shows a multi-select cap hint with the live selection count", () => {
    render(
      <QuestionStep
        question={CAPPED_MULTI_SELECT_QUESTION}
        value={["Hair", "Brows"]}
        onChange={jest.fn()}
      />,
    );

    expect(
      screen.getByText(/You can select more than one — choose up to 2 \(2 selected\)/i),
    ).toBeInTheDocument();
  });

  it("still allows deselecting a selected option at the cap", async () => {
    const user = userEvent.setup();
    const onChange = jest.fn();
    render(
      <QuestionStep
        question={CAPPED_MULTI_SELECT_QUESTION}
        value={["Hair", "Brows"]}
        onChange={onChange}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Hair" }));

    expect(onChange).toHaveBeenCalledWith(["Brows"]);
  });
});

describe("QuestionStep (text)", () => {
  it("calls onChange with the typed text and enforces maxLength", async () => {
    const user = userEvent.setup();
    const onChange = jest.fn();
    render(<QuestionStep question={TEXT_QUESTION} value={undefined} onChange={onChange} />);

    const textarea = screen.getByLabelText(TEXT_QUESTION.text);
    expect(textarea).toHaveAttribute("maxLength", "10");

    // `value` is controlled by the (unchanging) mock prop across keystrokes,
    // so each keystroke's event carries just that one character — type a
    // single character rather than asserting on the final accumulated value.
    await user.type(textarea, "h");

    expect(onChange).toHaveBeenCalledWith("h");
  });

  it("shows a character counter against the max length", () => {
    render(<QuestionStep question={TEXT_QUESTION} value="hello" onChange={jest.fn()} />);

    expect(screen.getByText("5/10")).toBeInTheDocument();
  });
});
