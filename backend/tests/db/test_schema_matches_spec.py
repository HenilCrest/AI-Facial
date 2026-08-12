"""Schema-vs-spec conformance test (TASK-2.9, DATABASE.md §8/§9).

Introspects the live PostgreSQL schema via SQLAlchemy's inspector
(backed by information_schema/pg_catalog) and asserts it matches the
tables, indexes, and FK delete rules documented in DATABASE.md. This
is the dedicated verification pass required by TASK-2.9, closing any
gap left by the individual per-table migration tasks.
"""

from sqlalchemy import inspect
from sqlalchemy.engine.reflection import Inspector

from app.db.session import engine

EXPECTED_TABLES = {
    "users",
    "questionnaire_responses",
    "uploaded_images",
    "facial_analyses",
    "payments",
    "report_files",
}

# Columns considered "sensitive/variable-shape" per DATABASE.md §9 —
# none of these may ever have an index.
JSONB_COLUMNS = {
    ("questionnaire_responses", "responses"),
    ("facial_analyses", "measurements"),
    ("facial_analyses", "analysis_content"),
}


def _all_indexed_column_sets(inspector: Inspector, table: str) -> list[set[str]]:
    return [
        {name for name in idx["column_names"] if name is not None}
        for idx in inspector.get_indexes(table)
    ] + [
        {name for name in uc["column_names"] if name is not None}
        for uc in inspector.get_unique_constraints(table)
    ]


def test_all_six_tables_exist() -> None:
    inspector = inspect(engine)
    assert EXPECTED_TABLES <= set(inspector.get_table_names())


def test_user_id_indexed_on_every_owning_table() -> None:
    inspector = inspect(engine)
    for table in ("questionnaire_responses", "uploaded_images", "facial_analyses"):
        column_sets = _all_indexed_column_sets(inspector, table)
        assert {"user_id"} in column_sets, f"{table} is missing a plain index on user_id"


def test_facial_analyses_composite_user_created_at_desc_index() -> None:
    inspector = inspect(engine)
    indexes = inspector.get_indexes("facial_analyses")
    match = next((idx for idx in indexes if idx["column_names"] == ["user_id", "created_at"]), None)
    assert match is not None, "missing composite (user_id, created_at) index on facial_analyses"
    assert match.get("column_sorting", {}).get("created_at") == (
        "desc",
    ), "facial_analyses composite index must sort created_at DESC (DATABASE.md §9)"


def test_facial_analyses_is_unlocked_and_status_indexed() -> None:
    inspector = inspect(engine)
    column_sets = _all_indexed_column_sets(inspector, "facial_analyses")
    assert {"is_unlocked"} in column_sets
    assert {"status"} in column_sets


def test_uploaded_images_validation_status_indexed() -> None:
    inspector = inspect(engine)
    column_sets = _all_indexed_column_sets(inspector, "uploaded_images")
    assert {"validation_status"} in column_sets


def test_payments_provider_checkout_session_id_unique_index() -> None:
    inspector = inspect(engine)
    indexes = {idx["name"]: idx for idx in inspector.get_indexes("payments")}
    idx = indexes["ix_payments_provider_checkout_session_id"]
    assert idx["unique"] is True
    assert idx["column_names"] == ["provider_checkout_session_id"]


def test_payments_provider_payment_intent_id_unique_when_present() -> None:
    inspector = inspect(engine)
    indexes = {idx["name"]: idx for idx in inspector.get_indexes("payments")}
    idx = indexes["ix_payments_provider_payment_intent_id_unique"]
    assert idx["unique"] is True
    assert "IS NOT NULL" in idx["dialect_options"]["postgresql_where"]


def test_payments_at_most_one_succeeded_per_analysis() -> None:
    inspector = inspect(engine)
    indexes = {idx["name"]: idx for idx in inspector.get_indexes("payments")}
    idx = indexes["ix_payments_one_succeeded_per_analysis"]
    assert idx["unique"] is True
    assert idx["column_names"] == ["facial_analysis_id"]
    assert "succeeded" in idx["dialect_options"]["postgresql_where"]


def test_facial_analysis_id_indexed_on_payments_and_report_files() -> None:
    inspector = inspect(engine)
    for table in ("payments", "report_files"):
        column_sets = _all_indexed_column_sets(inspector, table)
        assert {
            "facial_analysis_id"
        } in column_sets, f"{table} is missing an index on facial_analysis_id"


def test_report_files_composite_analysis_created_at_desc_index() -> None:
    inspector = inspect(engine)
    indexes = inspector.get_indexes("report_files")
    match = next(
        (idx for idx in indexes if idx["column_names"] == ["facial_analysis_id", "created_at"]),
        None,
    )
    assert (
        match is not None
    ), "missing composite (facial_analysis_id, created_at) index on report_files"
    assert match.get("column_sorting", {}).get("created_at") == (
        "desc",
    ), "report_files composite index must sort created_at DESC (DATABASE.md §9)"


def test_every_foreign_key_is_on_delete_restrict() -> None:
    inspector = inspect(engine)
    tables_with_fks = (
        "questionnaire_responses",
        "uploaded_images",
        "facial_analyses",
        "payments",
        "report_files",
    )
    for table in tables_with_fks:
        fks = inspector.get_foreign_keys(table)
        assert fks, f"{table} was expected to have at least one foreign key"
        for fk in fks:
            assert fk["options"].get("ondelete") == "RESTRICT", (
                f"{table}.{fk['constrained_columns']} FK must be "
                "ON DELETE RESTRICT (DATABASE.md §8)"
            )


def test_no_jsonb_column_has_an_index() -> None:
    inspector = inspect(engine)
    for table, column in JSONB_COLUMNS:
        for idx in inspector.get_indexes(table):
            assert (
                column not in idx["column_names"]
            ), f"{table}.{column} must not be indexed per DATABASE.md §9"
