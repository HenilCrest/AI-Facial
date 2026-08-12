// Tests for the redirect-intent utility (TASK-4.9).
import {
  consumeRedirectIntent,
  isAllowedRedirectPath,
  recordRedirectIntent,
} from "../useRedirectIntent";

beforeEach(() => {
  window.sessionStorage.clear();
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
  ])(
    "allows %s",
    (path) => {
      expect(isAllowedRedirectPath(path)).toBe(true);
    },
  );

  it.each(["/", "/signin", "/signup", "https://evil.com", "//evil.com", "/questionnaire/extra"])(
    "rejects %s",
    (path) => {
      expect(isAllowedRedirectPath(path)).toBe(false);
    },
  );
});

describe("recordRedirectIntent / consumeRedirectIntent", () => {
  it("round-trips an allow-listed path", () => {
    recordRedirectIntent("/questionnaire");

    expect(consumeRedirectIntent()).toBe("/questionnaire");
  });

  it("consuming clears the stored intent (one-shot)", () => {
    recordRedirectIntent("/capture");
    consumeRedirectIntent();

    expect(consumeRedirectIntent()).toBe("/dashboard");
  });

  it("falls back to /dashboard when nothing was recorded (direct Sign In/Sign Up)", () => {
    expect(consumeRedirectIntent()).toBe("/dashboard");
  });

  it("never records a non-allow-listed or external target", () => {
    recordRedirectIntent("https://evil.com");

    expect(consumeRedirectIntent()).toBe("/dashboard");
  });

  it("Start My Analysis while signed out resolves to Questionnaire", () => {
    recordRedirectIntent("/questionnaire");

    expect(consumeRedirectIntent()).toBe("/questionnaire");
  });

  it("direct Sign In/Sign Up from the nav resolves to Dashboard", () => {
    // No recordRedirectIntent call — the nav's Sign In/Sign Up links have
    // no prior gated-route intent to record.
    expect(consumeRedirectIntent()).toBe("/dashboard");
  });
});
