// Shared auth route helpers — unit smoke for the protected/public path lists.
import {
  isAllowedRedirectPath,
  isAuthPagePath,
  isProtectedPath,
} from "../authRoutes";

describe("isProtectedPath", () => {
  it.each([
    "/questionnaire",
    "/capture",
    "/upload",
    "/analysis",
    "/analysis/abc-123",
    "/dashboard",
    "/reports/abc-123",
  ])("marks %s as protected", (path) => {
    expect(isProtectedPath(path)).toBe(true);
  });

  it.each(["/", "/signin", "/signup", "/#how-it-works"])("marks %s as public", (path) => {
    expect(isProtectedPath(path)).toBe(false);
  });
});

describe("isAuthPagePath", () => {
  it.each(["/signin", "/signup"])("marks %s as an auth page", (path) => {
    expect(isAuthPagePath(path)).toBe(true);
  });

  it.each(["/", "/dashboard", "/questionnaire"])("marks %s as not an auth page", (path) => {
    expect(isAuthPagePath(path)).toBe(false);
  });
});

describe("isAllowedRedirectPath", () => {
  it.each([
    "/questionnaire",
    "/dashboard",
    "/capture",
    "/upload",
    "/analysis",
    "/analysis/abc-123",
    "/reports/abc-123",
  ])("allows %s as a post-auth return target", (path) => {
    expect(isAllowedRedirectPath(path)).toBe(true);
  });

  it.each(["/", "/signin", "https://evil.com", "/questionnaire/extra"])(
    "rejects %s",
    (path) => {
      expect(isAllowedRedirectPath(path)).toBe(false);
    },
  );
});
