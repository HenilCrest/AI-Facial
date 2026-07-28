// Jest configuration, wired via `next/jest` for zero-config SWC transform
// matching the app's own build pipeline. Coverage-reporting thresholds are
// TASK-12.1's job (Unit Test Suite Consolidation) — this is the baseline
// runner every module's component tests (starting with TASK-6.9) need.
const nextJest = require("next/jest");

const createJestConfig = nextJest({ dir: "./" });

/** @type {import('jest').Config} */
const customJestConfig = {
  testEnvironment: "jest-environment-jsdom",
  setupFilesAfterEnv: ["<rootDir>/jest.setup.ts"],
  moduleNameMapper: {
    "^@/(.*)$": "<rootDir>/src/$1",
  },
};

module.exports = createJestConfig(customJestConfig);
