.PHONY: lint format format-check typecheck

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
