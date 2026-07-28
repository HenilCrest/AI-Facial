"""Structured analysis JSON schema (TASK-8.7).

The 11 feature areas confirmed in `CLIENT_DISCUSSION_QA` / `API_SPEC.md`
§8.12 (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears),
reusing `questionnaire.config.FEATURE_AREAS` as the single source of truth
for the area list (`CLAUDE.md` §5 DRY) rather than redeclaring it.

`SCHEMA_VERSION` is what `facial_analyses.schema_version` (`DATABASE.md`
§5.4) records for every persisted row, so older reports remain
interpretable if this shape changes later (`ARCHITECTURE.md` §6 — an
open item, not yet needing a migration policy).
"""

from app.modules.questionnaire.config import FEATURE_AREAS

SCHEMA_VERSION = "1.0"

# The API_SPEC.md §8.12 example shows each feature area as an object with
# at least a "summary" field — that's the one field this schema requires;
# additional fields an LLM response includes are passed through untouched.
REQUIRED_FEATURE_KEYS: tuple[str, ...] = tuple(area.lower() for area in FEATURE_AREAS)
