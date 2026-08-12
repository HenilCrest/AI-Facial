// Single source of truth for which frontend routes require a signed-in
// session (`ARCHITECTURE.md` §9, `API_SPEC.md` §4). Used by middleware,
// RequireAuth redirect intents, and GuestOnly.
//
// Public: `/`, `/signin`, `/signup`, and static marketing anchors.
// Protected: questionnaire → capture → analysis → dashboard → reports.
// Legacy `/upload` stays protected if reached directly, but is hidden from
// the normal product flow (questionnaire and retries go to `/capture`).

export const SESSION_COOKIE_NAME = "session_token";

export const SIGN_IN_PATH = "/signin";
export const SIGN_UP_PATH = "/signup";
export const POST_AUTH_FALLBACK_PATH = "/dashboard";

/** Exact paths or prefixes that must not render without a session. */
const PROTECTED_PATH_PATTERNS: RegExp[] = [
  /^\/questionnaire(?:\/|$)/,
  /^\/capture(?:\/|$)/,
  /^\/upload(?:\/|$)/,
  /^\/analysis(?:\/|$)/,
  /^\/dashboard(?:\/|$)/,
  /^\/reports(?:\/|$)/,
];

/** Safe post-auth return targets (open-redirect prevention). */
const REDIRECT_INTENT_PATTERNS: RegExp[] = [
  /^\/questionnaire$/,
  /^\/dashboard$/,
  /^\/capture$/,
  /^\/upload$/,
  /^\/analysis$/,
  /^\/analysis\/[^/]+$/,
  /^\/reports\/[^/]+$/,
];

const AUTH_PAGE_PATTERNS: RegExp[] = [/^\/signin$/, /^\/signup$/];

export function isProtectedPath(pathname: string): boolean {
  return PROTECTED_PATH_PATTERNS.some((pattern) => pattern.test(pathname));
}

export function isAuthPagePath(pathname: string): boolean {
  return AUTH_PAGE_PATTERNS.some((pattern) => pattern.test(pathname));
}

export function isAllowedRedirectPath(path: string): boolean {
  return REDIRECT_INTENT_PATTERNS.some((pattern) => pattern.test(path));
}
