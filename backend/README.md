# Backend (FastAPI)

Modular monolith backend. Module boundaries mirror `ARCHITECTURE.md` §4: questionnaire, upload, analysis (cv + ai), payment, report, user. See `docs/ARCHITECTURE.md` and `docs/API_SPEC.md` before adding any code here.

## Setup

```
python -m venv .venv
.venv/Scripts/activate   # Windows; use .venv/bin/activate on macOS/Linux/Replit
pip install -e ".[dev]"
```

## Commands

| Command | Purpose |
|---|---|
| `uvicorn app.main:app --reload` | Run the dev server |
| `ruff check .` | Lint |
| `ruff format .` / `ruff format --check .` | Format / format check |
| `mypy .` | Type-check |

Or run all of lint/format-check/typecheck across both `backend/` and `frontend/` from the repo root via `make lint`, `make format-check`, `make typecheck` (see root `Makefile`).
