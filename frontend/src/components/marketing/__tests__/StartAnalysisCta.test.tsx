import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SessionProvider } from "@/hooks/useSession";
import { StartAnalysisCta } from "../StartAnalysisCta";

const push = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace: jest.fn() }),
}));

function renderCta(sessionValue: Parameters<typeof SessionProvider>[0]["value"]) {
  return render(
    <SessionProvider value={sessionValue}>
      <StartAnalysisCta />
    </SessionProvider>,
  );
}

beforeEach(() => {
  push.mockClear();
  window.sessionStorage.clear();
});

it("shows a loader then navigates to the questionnaire when signed in", async () => {
  const user = userEvent.setup();
  renderCta({
    user: { id: "u1", email: "jane@example.com", created_at: "2026-01-01T00:00:00Z" },
    isLoading: false,
    error: null,
  });

  await user.click(screen.getByRole("button", { name: /Start my analysis/i }));

  expect(screen.getByText("Loading...")).toBeInTheDocument();
  await waitFor(() => expect(push).toHaveBeenCalledWith("/questionnaire"));
});

it("shows a loader, records questionnaire intent, then navigates to sign-in when signed out", async () => {
  const user = userEvent.setup();
  renderCta({ user: null, isLoading: false, error: null });

  await user.click(screen.getByRole("button", { name: /Start my analysis/i }));

  expect(screen.getByText("Loading...")).toBeInTheDocument();
  await waitFor(() => expect(push).toHaveBeenCalledWith("/signin"));
  expect(window.sessionStorage.getItem("auth_redirect_intent")).toBe("/questionnaire");
});

it("keeps the loader up while the session is still resolving", async () => {
  const user = userEvent.setup();
  renderCta({ user: null, isLoading: true, error: null });

  await user.click(screen.getByRole("button", { name: /Start my analysis/i }));

  expect(screen.getByText("Loading...")).toBeInTheDocument();
  expect(push).not.toHaveBeenCalled();
});
