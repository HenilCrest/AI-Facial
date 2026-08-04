// Tests for the guest-only wrapper used on Sign In / Sign Up.
import { render, screen, waitFor } from "@testing-library/react";
import { SessionProvider } from "@/hooks/useSession";
import { GuestOnly } from "../GuestOnly";

const replace = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace }),
}));

function renderGuest(sessionValue: Parameters<typeof SessionProvider>[0]["value"]) {
  return render(
    <SessionProvider value={sessionValue}>
      <GuestOnly>
        <p>Auth form</p>
      </GuestOnly>
    </SessionProvider>,
  );
}

beforeEach(() => {
  replace.mockClear();
});

it("renders children for a signed-out visitor", async () => {
  renderGuest({ user: null, isLoading: false, error: null });

  expect(await screen.findByText("Auth form")).toBeInTheDocument();
});

it("shows a loading state while the session is resolving", () => {
  renderGuest({ user: null, isLoading: true, error: null });

  expect(screen.getByRole("status")).toHaveTextContent("Checking your session...");
  expect(screen.queryByText("Auth form")).not.toBeInTheDocument();
});

it("redirects a signed-in visitor to the dashboard", async () => {
  renderGuest({
    user: { id: "u1", email: "jane@example.com", created_at: "2026-01-01T00:00:00Z" },
    isLoading: false,
    error: null,
  });

  expect(screen.queryByText("Auth form")).not.toBeInTheDocument();
  await waitFor(() => expect(replace).toHaveBeenCalledWith("/dashboard"));
});
