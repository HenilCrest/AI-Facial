.PHONY: lint format format-check typecheck test test-coverage test-coverage-critical \
        test-performance test-audit

# Assumes: backend virtualenv is activated (see backend/README.md), and
# frontend dependencies are installed (npm install in frontend/).

lint:
	cd backend && ruff check .
	cd frontend && npm run lint

format:
	cd backend && ruff format .
	cd frontend && npm run format

format-check:
	cd backend && ruff format --check .
	cd frontend && npm run format:check

typecheck:
	cd backend && mypy .
	cd frontend && npm run typecheck

# --- Testing (TASK-12.1) --------------------------------------------------
# `test` is the fast development loop: no coverage instrumentation, and the
# `performance` marker (TASK-12.7) deselected because those measure
# wall-clock latency against a live LLM runtime rather than asserting
# pass/fail.
test:
	cd backend && pytest -m "not performance and not audit"
	cd frontend && npm test

# `test-coverage` is the CI/quality gate. Both halves fail the build below
# the >= 80% floor `TESTING_PLAN.md` §19 commits to (backend: pyproject.toml
# `[tool.coverage.report] fail_under`; frontend: jest.config.js
# `coverageThreshold`).
test-coverage:
	cd backend && pytest -m "not performance and not audit" --cov --cov-report=term-missing
	cd frontend && npm run test:coverage

# `TESTING_PLAN.md` §19 also sets **100%** on two specific scopes, and notes
# that coverage must be measured per-module "so a well-tested large module
# cannot mask an under-tested critical one". coverage.py supports only one
# global `fail_under`, so those scopes get their own pass here:
#   - payment checkout / webhook / unlock logic
#   - AI schema validation + retry logic
# Run the whole suite (not just the matching test dirs) so coverage of these
# modules from any test counts, matching how the repo-wide gate measures.
test-coverage-critical:
	cd backend && pytest -m "not performance and not audit" \
		--cov=app.modules.payment \
		--cov=app.modules.analysis.ai.response_validator \
		--cov=app.modules.analysis.ai.retry \
		--cov-report=term-missing --cov-fail-under=100

# TASK-12.7 latency baseline. Needs a live Ollama runtime (`LLM_RUNTIME_URL`);
# LLM tests skip themselves without one. `-s` is required — the printed
# numbers are the deliverable, and they are a *baseline*, not a pass/fail
# gate (`TESTING_PLAN.md` §19 defines no latency SLO).
test-performance:
	cd backend && pytest -m performance -s

# TASK-12.7 whole-database invariant sweep. Asserts over every row in
# whatever DATABASE_URL points at, so run it deliberately against staging or
# production as a pre-launch gate (TASK-13.1) — not against a dev database
# carrying hand-edited debug rows.
test-audit:
	cd backend && pytest -m audit -v
