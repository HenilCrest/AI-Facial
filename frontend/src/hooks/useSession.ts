// Hook + provider exposing the current authenticated user/session state
// (TASK-5.6) — rewritten from TASK-5.1's anonymous-cookie design now that
// account-based authentication is confirmed (`ARCHITECTURE.md` §4.2a/§9).
//
// On mount, `SessionProvider` calls `GET /api/v1/auth/me` (§8.0.4) to
// bootstrap signed-in/signed-out state: a `401` (no/invalid session) is an
// *expected* outcome for a signed-out visitor, not an error condition — it
// resolves to `user: null`, the same as any other unreachable-backend case,
// since both mean "we don't know who's signed in" for the purposes of every
// consumer (`RequireAuth`, the nav).
//
// `setUser` lets Sign In / Sign Up / Sign Out update that state and then
// navigate with the Next.js router (client-side), instead of a hard reload.
"use client";

import {
  createContext,
  createElement,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { userService, type CurrentUser } from "@/services/userService";

export interface SessionState {
  user: CurrentUser | null;
  isLoading: boolean;
  error: Error | null;
}

export interface SessionContextValue extends SessionState {
  /** Update session after sign-in/sign-up/sign-out without a full page reload. */
  setUser: (user: CurrentUser | null) => void;
}

const INITIAL_STATE: SessionState = { user: null, isLoading: true, error: null };

const SessionContext = createContext<SessionContextValue | null>(null);

export interface SessionProviderProps {
  children: ReactNode;
  /**
   * Test-only override: when provided, `SessionProvider` skips the real
   * `GET /auth/me` fetch and renders this state directly. Lets component
   * tests for authenticated-only routes (dashboard, questionnaire, upload,
   * analysis, reports) render as a signed-in user without mocking the
   * network — see `test-utils.tsx`.
   */
  value?: SessionState;
}

export function SessionProvider({ children, value }: SessionProviderProps) {
  const [state, setState] = useState<SessionState>(value ?? INITIAL_STATE);
  const usingOverride = value !== undefined;

  useEffect(() => {
    if (usingOverride) return;
    let ignore = false;

    userService
      .getCurrentUser()
      .then((user) => {
        if (!ignore) setState({ user, isLoading: false, error: null });
      })
      .catch(() => {
        if (!ignore) setState({ user: null, isLoading: false, error: null });
      });

    return () => {
      ignore = true;
    };
    // Runs once on mount only — `value` presence is a static test-time
    // choice, not a value this effect should react to.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (value !== undefined) setState(value);
  }, [value]);

  const setUser = useCallback((user: CurrentUser | null) => {
    setState((prev) => ({ ...prev, user, isLoading: false, error: null }));
  }, []);

  const contextValue = useMemo<SessionContextValue>(
    () => ({ ...state, setUser }),
    [state, setUser],
  );

  return createElement(SessionContext.Provider, { value: contextValue }, children);
}

export function useSession(): SessionContextValue {
  const context = useContext(SessionContext);
  if (context === null) {
    throw new Error("useSession must be used within a SessionProvider.");
  }
  return context;
}
