// Component tests for the UI primitives left uncovered by the per-module
// component suites (TASK-12.1 coverage consolidation).
//
// `TESTING_PLAN.md` §1.6 puts styling/presentational components in the
// **Lower** risk tier — "smoke-level coverage". These are deliberately
// shallow: they assert the accessibility contract each primitive promises
// (label association, `aria-invalid`, `role`, `aria-valuenow`), because that
// is the part a regression would silently break, not the class names.
import { render, screen } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import { Input } from "../Input";
import { Modal } from "../Modal";
import { PasswordInput } from "../PasswordInput";
import { ProgressBar } from "../ProgressBar";
import { Select } from "../Select";

describe("Input", () => {
  it("associates its label with the control", () => {
    render(<Input label="Email" />);

    expect(screen.getByLabelText("Email")).toBeInTheDocument();
  });

  it("renders without a label", () => {
    render(<Input placeholder="No label" />);

    expect(screen.getByPlaceholderText("No label")).toBeInTheDocument();
    expect(screen.queryByRole("label")).not.toBeInTheDocument();
  });

  it("exposes an error via aria-invalid and aria-describedby", () => {
    render(<Input label="Email" error="Enter a valid email." />);

    const input = screen.getByLabelText("Email");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("Enter a valid email.")).toHaveAttribute(
      "id",
      input.getAttribute("aria-describedby"),
    );
  });

  it("reports aria-invalid false and no describedby when there is no error", () => {
    render(<Input label="Email" />);

    const input = screen.getByLabelText("Email");
    expect(input).toHaveAttribute("aria-invalid", "false");
    expect(input).not.toHaveAttribute("aria-describedby");
  });

  it("honours a caller-supplied id over the generated one", () => {
    render(<Input label="Email" id="custom-id" />);

    expect(screen.getByLabelText("Email")).toHaveAttribute("id", "custom-id");
  });

  it("forwards native props and typed input to the underlying element", async () => {
    const user = userEvent.setup();
    render(<Input label="Email" type="email" className="extra" />);

    const input = screen.getByLabelText("Email");
    await user.type(input, "a@b.co");

    expect(input).toHaveAttribute("type", "email");
    expect(input).toHaveClass("extra");
    expect(input).toHaveValue("a@b.co");
  });
});

describe("PasswordInput", () => {
  it("starts masked and toggles visibility with the show/hide control", async () => {
    const user = userEvent.setup();
    render(<PasswordInput label="Password" />);

    const input = screen.getByLabelText("Password");
    expect(input).toHaveAttribute("type", "password");

    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(input).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: "Hide password" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await user.click(screen.getByRole("button", { name: "Hide password" }));
    expect(input).toHaveAttribute("type", "password");
  });

  it("associates its label and accepts typed input", async () => {
    const user = userEvent.setup();
    render(<PasswordInput label="Password" />);

    const input = screen.getByLabelText("Password");
    await user.type(input, "secret-value");
    expect(input).toHaveValue("secret-value");
  });
});

describe("Select", () => {
  const options = [
    { value: "f", label: "Female" },
    { value: "m", label: "Male" },
  ];

  it("renders its options and associates its label", () => {
    render(<Select label="Gender" options={options} />);

    expect(screen.getByLabelText("Gender")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Female" })).toHaveValue("f");
    expect(screen.getByRole("option", { name: "Male" })).toHaveValue("m");
  });

  it("renders a disabled placeholder option when given one", () => {
    render(<Select options={options} placeholder="Choose one" />);

    expect(screen.getByRole("option", { name: "Choose one" })).toBeDisabled();
  });

  it("omits the placeholder option when not given one", () => {
    render(<Select options={options} />);

    expect(screen.getAllByRole("option")).toHaveLength(2);
  });

  it("exposes an error via aria-invalid and aria-describedby", () => {
    render(<Select label="Gender" options={options} error="Required." />);

    const select = screen.getByLabelText("Gender");
    expect(select).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("Required.")).toHaveAttribute(
      "id",
      select.getAttribute("aria-describedby"),
    );
  });

  it("selects an option on change", async () => {
    const user = userEvent.setup();
    const onChange = jest.fn();
    render(<Select label="Gender" options={options} onChange={onChange} id="g" className="x" />);

    await user.selectOptions(screen.getByLabelText("Gender"), "m");

    expect(onChange).toHaveBeenCalled();
    expect(screen.getByLabelText("Gender")).toHaveValue("m");
  });
});

describe("Modal", () => {
  it("renders nothing while closed", () => {
    render(
      <Modal isOpen={false} onClose={jest.fn()} title="Confirm">
        <p>Body</p>
      </Modal>,
    );

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("renders as a labelled modal dialog with its children and footer", () => {
    render(
      <Modal isOpen onClose={jest.fn()} title="Confirm" footer={<button>OK</button>}>
        <p>Body</p>
      </Modal>,
    );

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAttribute("aria-label", "Confirm");
    expect(screen.getByText("Body")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "OK" })).toBeInTheDocument();
  });

  it("renders without a title, omitting the header and close button", () => {
    render(
      <Modal isOpen onClose={jest.fn()}>
        <p>Body</p>
      </Modal>,
    );

    expect(screen.queryByRole("button", { name: "Close" })).not.toBeInTheDocument();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("closes on the close button", async () => {
    const user = userEvent.setup();
    const onClose = jest.fn();
    render(
      <Modal isOpen onClose={onClose} title="Confirm">
        <p>Body</p>
      </Modal>,
    );

    await user.click(screen.getByRole("button", { name: "Close" }));

    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("closes on an overlay click but not on a click inside the dialog", async () => {
    const user = userEvent.setup();
    const onClose = jest.fn();
    render(
      <Modal isOpen onClose={onClose} title="Confirm">
        <p>Body</p>
      </Modal>,
    );

    await user.click(screen.getByText("Body"));
    expect(onClose).not.toHaveBeenCalled();

    // The overlay is the dialog's parent; clicking it directly is the
    // click-outside-to-dismiss path.
    await user.click(screen.getByRole("presentation"));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

describe("ProgressBar", () => {
  it("exposes value/min/max on the progressbar role", () => {
    render(<ProgressBar value={30} max={60} />);

    const bar = screen.getByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "30");
    expect(bar).toHaveAttribute("aria-valuemin", "0");
    expect(bar).toHaveAttribute("aria-valuemax", "60");
  });

  it("clamps a value below zero and above max", () => {
    const { rerender } = render(<ProgressBar value={-10} />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "0");

    rerender(<ProgressBar value={150} />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
  });

  it("renders a label and an optional percentage", () => {
    render(<ProgressBar value={5} max={20} label="Question 5 of 20" showPercentage />);

    expect(screen.getByText("Question 5 of 20")).toBeInTheDocument();
    expect(screen.getByText("25%")).toBeInTheDocument();
  });

  it("omits the label row entirely when given neither label nor percentage", () => {
    render(<ProgressBar value={5} />);

    expect(screen.queryByText("5%")).not.toBeInTheDocument();
  });

  it("reports 0% rather than dividing by zero when max is 0", () => {
    render(<ProgressBar value={0} max={0} showPercentage />);

    expect(screen.getByText("0%")).toBeInTheDocument();
  });
});
