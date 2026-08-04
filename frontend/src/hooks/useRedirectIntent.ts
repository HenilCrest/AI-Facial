// Redirect-intent utility (TASK-4.9): remembers the page a signed-out
// visitor was trying to reach before being sent to Sign In/Sign Up, and
// resolves back to it on success. Only ever resolves against a small,
// hardcoded allow-list of internal paths — never an arbitrary
// client-supplied/external URL (open-redirect prevention,
// `ARCHITECTURE.md` §9's confirmed navigation invariant).
"use client";

import {
  POST_AUTH_FALLBACK_PATH,
  isAllowedRedirectPath,
} from "@/config/authRoutes";

const STORAGE_KEY = "auth_redirect_intent";

export { isAllowedRedirectPath };

/** Called by `RequireAuth` right before redirecting a signed-out visitor to sign-in. */
export function recordRedirectIntent(path: string): void {
  if (typeof window === "undefined") return;
  const pathname = path.split("?")[0] ?? path;
  if (!isAllowedRedirectPath(pathname)) return;
  window.sessionStorage.setItem(STORAGE_KEY, pathname);
}

/**
 * Resolves where to send the visitor after a successful sign-in/sign-up.
 * Preference order:
 * 1. `?next=` query param (set by middleware / RequireAuth)
 * 2. sessionStorage intent recorded by RequireAuth / StartAnalysisCta
 * 3. `/dashboard` fallback for a direct Sign In/Sign Up visit
 */
export function resolvePostAuthPath(search?: string): string {
  if (typeof window !== "undefined" || search !== undefined) {
    const query = search ?? (typeof window !== "undefined" ? window.location.search : "");
    const next = new URLSearchParams(query).get("next");
    if (next) {
      try {
        const decoded = decodeURIComponent(next);
        const pathname = decoded.split("?")[0] ?? decoded;
        if (isAllowedRedirectPath(pathname) && decoded.startsWith("/")) {
          return decoded;
        }
      } catch {
        // Malformed `next` — fall through to storage / fallback.
      }
    }
  }
  return consumeRedirectIntent();
}

/**
 * Called by the sign-in/sign-up pages after a successful auth. Returns the
 * recorded intent if (and only if) it's still allow-listed, otherwise
 * `/dashboard` — matching the confirmed invariant that a direct Sign
 * In/Sign Up (no prior intent) lands on the dashboard.
 */
export function consumeRedirectIntent(): string {
  if (typeof window === "undefined") return POST_AUTH_FALLBACK_PATH;
  const stored = window.sessionStorage.getItem(STORAGE_KEY);
  window.sessionStorage.removeItem(STORAGE_KEY);
  if (stored && isAllowedRedirectPath(stored)) {
    return stored;
  }
  return POST_AUTH_FALLBACK_PATH;
}

export function useRedirectIntent() {
  return {
    recordRedirectIntent,
    consumeRedirectIntent,
    resolvePostAuthPath,
    isAllowedRedirectPath,
  };
}
