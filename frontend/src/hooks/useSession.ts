// Hook + provider exposing the current user/session identity (TASK-4.4 shape,
// wired to the real bootstrap mechanism in TASK-5.3).
//
// TASK-5.1 resolved Open Item #1 as a fully anonymous, cookie-based session:
// the backend issues an httpOnly `session_token` cookie transparently as a
// side effect of the first request to a guest-compatible endpoint
// (API_SPEC.md §4), and every subsequent request carries it automatically
// via `credentials: "include"` (already wired in apiClient.ts). No explicit
// call is made from here to "establish" a session, for two reasons:
//   1. API_SPEC.md defines no dedicated bootstrap/identity endpoint (no
//      `GET /api/v1/users/me`) — inventing one is outside this module's
//      confirmed scope (CLAUDE.md §10).
//   2. The cookie is deliberately httpOnly so client-side JS can never read
//      it — an XSS bug must not be able to exfiltrate a credential that
//      grants access to a user's in-progress report (CLAUDE.md §14).
// Consequently `userId` cannot be resolved client-side today; it stays
// `null` until a future phase adds a confirmed identity-echoing endpoint.
// A `SessionProvider` still exists so every component reads the same
// shared state (rather than each `useSession()` call holding independent,
// always-identical local state) and so this is the one place a future
// bootstrap signal would update from.
"use client";

import { createContext, createElement, useContext, useState, type ReactNode } from "react";

export interface SessionState {
  userId: string | null;
  isLoading: boolean;
  error: Error | null;
}

const INITIAL_STATE: SessionState = { userId: null, isLoading: false, error: null };

const SessionContext = createContext<SessionState | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state] = useState<SessionState>(INITIAL_STATE);
  return createElement(SessionContext.Provider, { value: state }, children);
}

export function useSession(): SessionState {
  const context = useContext(SessionContext);
  if (context === null) {
    throw new Error("useSession must be used within a SessionProvider.");
  }
  return context;
}
