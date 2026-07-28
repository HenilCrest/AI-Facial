// Hook exposing the current user/session identity (TASK-4.4 shape; wired to a
// real bootstrap mechanism in TASK-5.3). The authentication mechanism itself
// is Open Item #1 (checkpoint TASK-5.1, unresolved) — no bootstrap endpoint is
// called here because none is confirmed by API_SPEC.md. Per API_SPEC.md §4,
// a guest session may instead be established as a side effect of the first
// authenticated API call (a cookie set by the backend), so this hook currently
// only exposes the state shape TASK-5.3 will populate.
"use client";

import { useState } from "react";

export interface SessionState {
  userId: string | null;
  isLoading: boolean;
  error: Error | null;
}

export function useSession(): SessionState {
  const [state] = useState<SessionState>({ userId: null, isLoading: false, error: null });
  return state;
}
