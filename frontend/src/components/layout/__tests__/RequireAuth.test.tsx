// Tests for the auth-gated route wrapper (TASK-4.8).
import { render, screen, waitFor } from "@testing-library/react";
import { SessionProvider } from "@/hooks/useSession";
import { RequireAuth } from "../RequireAuth";

const replace = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace }),
}));

function renderGated(sessionValue: Parameters<typeof SessionProvider>[0]["value"]) {
  return render(
    <SessionProvider value={sessionValue}>
      <RequireAuth>
        <p>Protected content</p>
      </RequireAuth>
    </SessionProvider>,
  );
}

beforeEach(() => {
  replace.mockClear();
  window.sessionStorage.clear();
  Object.defineProperty(window, "location", {
    configurable: true,
    value: {
      href: "http://localhost/questionnaire",
      pathname: "/questionnaire",
      search: "",
    },
  });
});

it("shows a loading state and never renders the page while the session is resolving", () => {
  renderGated({ user: null, isLoading: true, error: null });

  expect(screen.getByRole("status")).toHaveTextContent("Checking your session...");
  expect(screen.queryByText("Protected content")).not.toBeInTheDocument();
});

it("redirects to sign-in, recording the intended path, and never renders the page for a signed-out visitor", async () => {
  renderGated({ user: null, isLoading: false, error: null });

  expect(screen.queryByText("Protected content")).not.toBeInTheDocument();
  await waitFor(() =>
    expect(replace).toHaveBeenCalledWith("/signin?next=%2Fquestionnaire"),
  );
  expect(window.sessionStorage.getItem("auth_redirect_intent")).toBe("/questionnaire");
});

it("renders the page for a signed-in visitor", async () => {
  renderGated({
    user: { id: "u1", email: "jane@example.com", created_at: "2026-01-01T00:00:00Z" },
    isLoading: false,
    error: null,
  });

  expect(await screen.findByText("Protected content")).toBeInTheDocument();
});
