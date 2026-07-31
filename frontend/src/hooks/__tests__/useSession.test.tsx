// Tests for the session hook/provider (TASK-12.1 coverage consolidation).
//
// The session is deliberately opaque client-side: TASK-5.1 resolved Open
// Item #1 as an httpOnly cookie the browser sends automatically, which JS
// cannot read (`CLAUDE.md` §14). These tests pin that contract in place —
// `userId` staying `null` is the *designed* behaviour, not a stub awaiting
// implementation, so a future change that starts leaking an identity into
// client-readable state should fail here and be reviewed deliberately.
import { render, screen } from "@testing-library/react";
import { SessionProvider, useSession } from "../useSession";

function SessionProbe() {
  const session = useSession();
  return (
    <ul>
      <li>userId: {String(session.userId)}</li>
      <li>isLoading: {String(session.isLoading)}</li>
      <li>error: {String(session.error)}</li>
    </ul>
  );
}

it("exposes the anonymous, not-yet-resolvable session state to consumers", () => {
  render(
    <SessionProvider>
      <SessionProbe />
    </SessionProvider>,
  );

  expect(screen.getByText("userId: null")).toBeInTheDocument();
  expect(screen.getByText("isLoading: false")).toBeInTheDocument();
  expect(screen.getByText("error: null")).toBeInTheDocument();
});

it("shares one state object across every consumer under the same provider", () => {
  // The provider exists specifically so `useSession()` calls are not each
  // holding independent local state (see the module docstring).
  const seen: unknown[] = [];

  function Collector() {
    seen.push(useSession());
    return null;
  }

  render(
    <SessionProvider>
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
