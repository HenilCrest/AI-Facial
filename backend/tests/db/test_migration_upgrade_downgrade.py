"""Migration upgrade/downgrade test harness (P2-QA-004).

`PHASE2_DATABASE.md` §23/§28 and `PHASE2_TASKS.md` §23 (P2-QA-004) call for
the full Phase 2 migration set to be "independently re-testable as part of
the standard QA cycle," not just verified once at initial build time
(`test_schema_matches_spec.py` already checks the *currently applied*
schema against the ORM models, but never actually exercises `downgrade()`).

This drives the real `alembic upgrade`/`alembic downgrade` commands against
an **isolated PostgreSQL schema** — never the shared dev database's `public`
schema every other test's `db_session` fixture reads from — by pointing a
throwaway `DATABASE_URL` (same server/database, different `search_path`) at
a schema created and dropped for this test alone. This is the only way to
safely run a real `downgrade base` (which drops every table) as an
automated, repeatable test rather than a manual one-off.
"""

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

from app.core.config import Settings

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _base_database_url() -> str:
    return Settings().database_url


@pytest.fixture()
def isolated_schema() -> Iterator[str]:
    """A fresh, empty schema on the real configured database, dropped after."""
    schema = f"migration_test_{uuid.uuid4().hex[:12]}"
    admin_url = _base_database_url().replace("postgresql+psycopg://", "postgresql://")
    conn = psycopg.connect(admin_url, autocommit=True)
    try:
        conn.execute(f'CREATE SCHEMA "{schema}"')
        yield schema
    finally:
        conn.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        conn.close()


def _run_alembic(*args: str, schema: str) -> subprocess.CompletedProcess[str]:
    """Run an Alembic command against `schema`, never the shared dev `public` schema.

    `PGOPTIONS` (respected by libpq, which psycopg wraps) pins the
    connection's `search_path` to `schema` — every Alembic-generated
    `CREATE TABLE`/`DROP TABLE` is unqualified, so it resolves there
    instead. This is enough to isolate an entire migration run without
    needing `CREATEDB` privilege (`ai_facial_app` does not have it;
    verified against the dev database), and without the `%`-encoded query
    string `configparser`'s interpolation (used internally by Alembic's
    `set_main_option`) rejects.
    """
    env = os.environ.copy()
    env["DATABASE_URL"] = _base_database_url()
    env["PGOPTIONS"] = f"-c search_path={schema}"
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )


def _table_names(schema: str) -> set[str]:
    admin_url = _base_database_url().replace("postgresql+psycopg://", "postgresql://")
    conn = psycopg.connect(admin_url)
    try:
        rows = conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = %s",
            (schema,),
        ).fetchall()
        return {row[0] for row in rows}
    finally:
        conn.close()


class TestMigrationUpgradeDowngrade:
    def test_upgrade_head_from_empty_creates_every_expected_table(
        self, isolated_schema: str
    ) -> None:
        """A clean database reaches `head` via the full ordered migration chain."""
        result = _run_alembic("upgrade", "head", schema=isolated_schema)

        assert result.returncode == 0, result.stderr
        tables = _table_names(isolated_schema)
        # The full Phase 1 + Phase 2 table set (`DATABASE.md` §4,
        # `PHASE2_DATABASE.md` §4) — every migration's `create_table` target.
        assert tables >= {
            "users",
            "questionnaire_responses",
            "uploaded_images",
            "facial_analyses",
            "payments",
            "report_files",
            "pose_capture_sets",
            "pose_images",
            "analysis_derived_assets",
            "before_after_assets",
            "alembic_version",
        }

    def test_downgrade_base_removes_every_table_the_migrations_created(
        self, isolated_schema: str
    ) -> None:
        """`downgrade base` is the exact inverse of the full `upgrade head` chain.

        `PHASE2_DATABASE.md` §28's rollback requirement — every migration
        this project ships must have a working `downgrade()`, not just an
        `upgrade()`, and this is the only test that actually calls it.
        """
        upgrade = _run_alembic("upgrade", "head", schema=isolated_schema)
        assert upgrade.returncode == 0, upgrade.stderr

        downgrade = _run_alembic("downgrade", "base", schema=isolated_schema)
        assert downgrade.returncode == 0, downgrade.stderr

        tables = _table_names(isolated_schema)
        # `alembic_version` itself is never dropped by `downgrade base` (it
        # is Alembic's own bookkeeping table, not a migration's target) —
        # every *application* table must be gone.
        assert tables <= {"alembic_version"}, f"downgrade base left tables behind: {tables}"

    def test_a_full_upgrade_downgrade_upgrade_cycle_is_repeatable(
        self, isolated_schema: str
    ) -> None:
        """Backward-compatibility regression: the chain survives a second pass.

        Guards against a migration whose `downgrade()` leaves behind a
        constraint, index, or enum type with a name its own `upgrade()`
        assumes doesn't exist yet — a class of bug `upgrade head` on a
        clean database alone cannot catch.
        """
        first_up = _run_alembic("upgrade", "head", schema=isolated_schema)
        assert first_up.returncode == 0, first_up.stderr

        down = _run_alembic("downgrade", "base", schema=isolated_schema)
        assert down.returncode == 0, down.stderr

        second_up = _run_alembic("upgrade", "head", schema=isolated_schema)
        assert second_up.returncode == 0, second_up.stderr

        tables = _table_names(isolated_schema)
        assert "facial_analyses" in tables
        assert "pose_capture_sets" in tables
