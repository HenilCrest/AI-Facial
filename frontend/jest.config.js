// Jest configuration, wired via `next/jest` for zero-config SWC transform
// matching the app's own build pipeline. This is the baseline runner every
// module's component tests (starting with TASK-6.9) need; TASK-12.1 added
// the coverage reporting and the enforced threshold below.
const nextJest = require("next/jest");

const createJestConfig = nextJest({ dir: "./" });

/** @type {import('jest').Config} */
const customJestConfig = {
  testEnvironment: "jest-environment-jsdom",
  setupFilesAfterEnv: ["<rootDir>/jest.setup.ts"],
  moduleNameMapper: {
    "^@/(.*)$": "<rootDir>/src/$1",
  },

  // --- Coverage (TASK-12.1) ---------------------------------------------
  // Reporting is opt-in via `npm run test:coverage` (the repo root's
  // `make test-coverage` gate), not on every `npm test` — instrumentation
  // is pure overhead during development. `collectCoverageFrom` still lives
  // here so an untested file counts as 0% rather than being invisible to
  // the threshold, which is the whole point of the gate.
  collectCoverageFrom: [
    "src/**/*.{ts,tsx}",
    // Type-only declarations contain no executable statements.
    "!src/**/*.d.ts",
    // Next.js App Router framework files (layout/loading/error boundaries,
    // `next.config`-adjacent shims) are rendered by the framework, not by
    // this app's own logic — exercised end-to-end in TASK-12.8's manual
    // pass rather than by component tests.
    "!src/app/**/layout.tsx",
  ],
  coverageReporters: ["text", "lcov"],

  // `TESTING_PLAN.md` §19: "Frontend overall >= 80%". Enforced as a hard
  // failure, matching the backend gate in `backend/pyproject.toml`
  // `[tool.coverage.report]`. Same rationale for the number: 80% is what
  // the approved test plan commits to; the measured baseline at the time
  // this gate was introduced (TASK-12.1, 2026-07-31) is recorded in
  // `docs/qa/manual_qa_checklist.md` alongside the backend figure.
  coverageThreshold: {
    global: {
      statements: 80,
      branches: 80,
      functions: 80,
      lines: 80,
    },
  },
};

module.exports = createJestConfig(customJestConfig);
