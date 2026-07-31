// Component tests for Pagination (TASK-11.3): page/page_size/total-driven
// controls matching `GET /api/v1/reports`'s response shape (§8.11).
import { render, screen } from "@/test-utils";
import userEvent from "@testing-library/user-event";
import { Pagination } from "../Pagination";

it("renders nothing when there is only one page", () => {
  render(<Pagination page={1} pageSize={20} total={5} onPageChange={jest.fn()} />);

  expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
});

it("shows the current page and page count for a multi-page result", () => {
  render(<Pagination page={2} pageSize={20} total={45} onPageChange={jest.fn()} />);

  expect(screen.getByText("Page 2 of 3")).toBeInTheDocument();
});

it("disables Previous on the first page and Next on the last page", () => {
  const { rerender } = render(
    <Pagination page={1} pageSize={20} total={45} onPageChange={jest.fn()} />,
  );
  expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Next" })).not.toBeDisabled();

  rerender(<Pagination page={3} pageSize={20} total={45} onPageChange={jest.fn()} />);
  expect(screen.getByRole("button", { name: "Previous" })).not.toBeDisabled();
  expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
});

it("calls onPageChange with the adjacent page on click", async () => {
  const user = userEvent.setup();
  const onPageChange = jest.fn();
  render(<Pagination page={2} pageSize={20} total={45} onPageChange={onPageChange} />);

  await user.click(screen.getByRole("button", { name: "Next" }));
  expect(onPageChange).toHaveBeenCalledWith(3);

  await user.click(screen.getByRole("button", { name: "Previous" }));
  expect(onPageChange).toHaveBeenCalledWith(1);
});
