// Tests for the session hook/provider (TASK-5.6).
//
// Rewritten from the anonymous-cookie design: `SessionProvider` now
// bootstraps real signed-in/signed-out state from `GET /api/v1/auth/me`
// on mount, via `userService` (mocked here, per the same convention every
// other module-service consumer uses).
import { render, screen, waitFor } from "@testing-library/react";
import { SessionProvider, useSession } from "../useSession";
import { userService } from "@/services/userService";
import { ApiError } from "@/services/apiClient";

jest.mock("@/services/userService", () => ({
  userService: { getCurrentUser: jest.fn() },
}));

const mockedUserService = userService as jest.Mocked<typeof userService>;

beforeEach(() => {
  jest.clearAllMocks();
});

function SessionProbe() {
  const session = useSession();
  return (
    <ul>
      <li>user: {session.user ? session.user.email : "null"}</li>
      <li>isLoading: {String(session.isLoading)}</li>
      <li>error: {String(session.error)}</li>
      <li>setUser: {typeof session.setUser}</li>
    </ul>
  );
}

it("starts loading, then resolves to the signed-in user on a successful /auth/me", async () => {
  mockedUserService.getCurrentUser.mockResolvedValue({
    id: "u1",
    email: "jane@example.com",
    created_at: "2026-01-01T00:00:00Z",
  });

  render(
    <SessionProvider>
      <SessionProbe />
    </SessionProvider>,
  );

  expect(screen.getByText("isLoading: true")).toBeInTheDocument();
  await waitFor(() => expect(screen.getByText("user: jane@example.com")).toBeInTheDocument());
  expect(screen.getByText("isLoading: false")).toBeInTheDocument();
});

it("resolves to a signed-out (null) user on a 401 from /auth/me — not an error state", async () => {
  mockedUserService.getCurrentUser.mockRejectedValue(new ApiError("Authentication required.", 401));

  render(
    <SessionProvider>
      <SessionProbe />
    </SessionProvider>,
  );

  await waitFor(() => expect(screen.getByText("isLoading: false")).toBeInTheDocument());
  expect(screen.getByText("user: null")).toBeInTheDocument();
  expect(screen.getByText("error: null")).toBeInTheDocument();
});

it("treats a hung /auth/me bootstrap as signed-out after the timeout", async () => {
  jest.useFakeTimers();
  try {
    mockedUserService.getCurrentUser.mockImplementation(
      ({ signal }: { signal?: AbortSignal } = {}) =>
        new Promise((_resolve, reject) => {
          signal?.addEventListener("abort", () =>
            reject(new DOMException("Aborted", "AbortError")),
          );
        }),
    );

    render(
      <SessionProvider>
        <SessionProbe />
      </SessionProvider>,
    );

    expect(screen.getByText("isLoading: true")).toBeInTheDocument();
    await jest.advanceTimersByTimeAsync(5_000);
    expect(screen.getByText("isLoading: false")).toBeInTheDocument();
    expect(screen.getByText("user: null")).toBeInTheDocument();
  } finally {
    jest.useRealTimers();
  }
});

it("accepts a `value` override for tests, skipping the real fetch entirely", () => {
  render(
    <SessionProvider value={{ user: null, isLoading: false, error: null }}>
      <SessionProbe />
    </SessionProvider>,
  );

  expect(screen.getByText("user: null")).toBeInTheDocument();
  expect(mockedUserService.getCurrentUser).not.toHaveBeenCalled();
});

it("shares one state object across every consumer under the same provider", () => {
  const seen: unknown[] = [];

  function Collector() {
    seen.push(useSession());
    return null;
  }

  render(
    <SessionProvider value={{ user: null, isLoading: false, error: null }}>
      <Collector />
      <Collector />
    </SessionProvider>,
  );

  expect(seen).toHaveLength(2);
  expect(seen[0]).toBe(seen[1]);
});

it("throws a directive error when used outside a SessionProvider", () => {
  const consoleError = jest.spyOn(console, "error").mockImplementation(() => {});

  expect(() => render(<SessionProbe />)).toThrow(
    "useSession must be used within a SessionProvider.",
  );

  consoleError.mockRestore();
});
