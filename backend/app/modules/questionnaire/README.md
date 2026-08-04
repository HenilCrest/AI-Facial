# Questionnaire Module

Captures and validates the branching onboarding questionnaire. See ARCHITECTURE.md §4.3.

## Endpoints (`API_SPEC.md` §8.1-8.3)

- `GET /api/v1/questionnaire` — serves the versioned definition from `config.py`. No auth required (static, non-user-specific).
- `POST /api/v1/questionnaire/responses` — requires authentication (TASK-5.3; `get_current_user` rejects a missing/invalid session with `401`, no anonymous-bootstrap fallback). Always inserts a new row (`DATABASE.md` §5.2 — a user may retry with more than one response set).
- `GET /api/v1/questionnaire/responses/{id}` — ownership-scoped; `403` if the caller isn't the owner, `404` if the id doesn't exist.

## Definition/branching (`config.py`)

The question set and branch rules are versioned application configuration, not a database table (`DATABASE.md` §5.2 Notes) — only *answers* are persisted, in `questionnaire_responses`. Each question's `next` maps an answer value to the next question id, with a `"default"` fallback (always used for `multi_select`, since branching on a set of chosen options has no single lookup key). The included question set is a representative starter covering both question types and multi-level branching — the final, client-confirmed 23-question content (per `REQUIREMENT_ENGINEERING.md`) is a follow-up content task, not a mechanism change (`TASKS.md` TASK-6.1 note).

## Branch-validation rule (`service.py`, TASK-6.5)

A `completed: true` submission is only accepted if every question actually reached by walking the branch graph with the given answers has itself been answered — starting from the definition's first question and following `next` until a terminal (no further `next` entry) is reached. Questions never reached by the given answers are not required. `completed: false` (or omitted) skips this check, supporting the resume-in-progress save `ARCHITECTURE.md` §10 describes.
