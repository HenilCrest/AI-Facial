"""P2-SEC-006 (Phase 15): logging hygiene across every new Phase 2 stage.

`PHASE2_ARCHITECTURE.md` §25 / `CLAUDE.md` §14: "Never logged: raw images,
sensitive questionnaire answers, full AI prompts, private asset URLs,
secrets." A manual source audit (this task's own Testing Notes call for a
"log-output audit against a full sample analysis run") confirmed every
current `logger.*` call site in the modules below only logs ids, feature
names, pose types, and status strings.

This file turns that one-time audit into a standing static-analysis
regression: it parses each module's source and fails if any `logger.*`
call site references a variable whose name suggests raw image bytes, a
full prompt, a private URL, or a secret/credential — catching a future
regression at commit time rather than requiring a repeat manual audit.
"""

import ast
import importlib
import inspect
import textwrap
from pathlib import Path

import pytest

#: Every module Phase 15's audit covers — capture, CV, scoring, narrative/AI,
#: and Before/After generation (`PHASE2_TASKS.md` §21, P2-SEC-006 scope).
AUDITED_MODULES = [
    "app.modules.capture.router",
    "app.modules.capture.service",
    "app.modules.capture.pose_validation",
    "app.modules.analysis.phase2_pipeline",
    "app.modules.analysis.phase2_scoring_pipeline",
    "app.modules.analysis.service",
    "app.modules.analysis.derived_asset_generation",
    "app.modules.analysis.before_after_generation",
    "app.modules.analysis.ai.llm_factory",
    "app.modules.analysis.ai.retry",
    "app.modules.analysis.ai.hosted_llm_client",
    "app.modules.report.enrichment",
    "app.modules.report.phase2_feature_narrative",
]

#: `app.modules.report.service` is deliberately NOT in `AUDITED_MODULES`:
#: it mixes long-standing Phase 1 methods (e.g. the `report_files`
#: PDF-read path, which does log `report_file.storage_reference` on a
#: read failure — pre-existing Phase 1 behavior, out of Phase 15's scope
#: per `CLAUDE.md` §3.4.2, "Phase 1 stays authoritative... not modified...
#: by any Phase 2 document") with the new Phase 2 methods this task does
#: govern. A whole-module AST scan can't distinguish the two, and
#: flagging/fixing the Phase 1 line here would be exactly the
#: "Phase 2 needs it" scope creep §3.4.2 warns against. The Phase
#: 2-specific methods (`get_visual_evidence_derived`,
#: `get_before_after_status`, `_describe_before_after_entry`) were
#: manually audited instead (Phase 15 audit notes) and confirmed to log
#: only `analysis_id`/`asset.id`, never a `url`/`storage_reference` value.

#: Substrings of a referenced *identifier* (attribute access or bare name)
#: that would indicate the forbidden content categories from §25/§14 —
#: matched against `ast.Name`/`ast.Attribute` nodes inside a logging call's
#: arguments, not against string literals (a log *format string* naming a
#: field like "storage_reference" in prose is fine; passing the variable
#: itself as a value is not).
FORBIDDEN_IDENTIFIER_SUBSTRINGS = (
    "image_bytes",
    "source_bytes",
    "clean_bytes",
    "raw_bytes",
    "prompt",
    "storage_reference",
    "generated_storage_reference",
    "presigned",
    "signed_url",
    "api_key",
    "secret",
    "password",
)


def _iter_logger_call_identifier_names(tree: ast.Module) -> list[str]:
    """Every `Name`/`Attribute` identifier passed as an argument to a
    `logger.<level>(...)` call (positional args and `exc_info`/`extra`
    keyword values alike) — not the log-level name itself, not the format
    string literal."""
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "logger"
        ):
            continue
        for child in list(node.args) + [kw.value for kw in node.keywords]:
            for sub in ast.walk(child):
                if isinstance(sub, ast.Name):
                    found.append(sub.id)
                elif isinstance(sub, ast.Attribute):
                    found.append(sub.attr)
    return found


@pytest.mark.parametrize("module_path", AUDITED_MODULES)
def test_no_logger_call_references_a_forbidden_identifier(module_path: str) -> None:
    module = importlib.import_module(module_path)
    source_file = module.__file__
    assert source_file is not None
    tree = ast.parse(Path(source_file).read_text(encoding="utf-8"))

    identifiers = _iter_logger_call_identifier_names(tree)

    offending = [
        identifier
        for identifier in identifiers
        for needle in FORBIDDEN_IDENTIFIER_SUBSTRINGS
        if needle in identifier.lower()
    ]

    assert not offending, (
        f"{module_path}: a logger call references {offending} — "
        "raw images/prompts/URLs/secrets must never be logged (PHASE2_ARCHITECTURE.md §25)"
    )


#: The Phase 2-specific methods within the mixed `report/service.py` module
#: (see the `AUDITED_MODULES` comment above for why the whole module isn't
#: scanned) — function-scoped so the check stays precise to Phase 2 code.
_REPORT_SERVICE_PHASE2_METHODS = (
    "get_visual_evidence_derived",
    "get_before_after_available_features",
    "get_before_after_status",
    "_describe_before_after_entry",
)


@pytest.mark.parametrize("method_name", _REPORT_SERVICE_PHASE2_METHODS)
def test_report_service_phase2_methods_have_no_forbidden_logger_reference(
    method_name: str,
) -> None:
    from app.modules.report.service import ReportService

    method = getattr(ReportService, method_name)
    tree = ast.parse(textwrap.dedent(inspect.getsource(method)))

    identifiers = _iter_logger_call_identifier_names(tree)
    offending = [
        identifier
        for identifier in identifiers
        for needle in FORBIDDEN_IDENTIFIER_SUBSTRINGS
        if needle in identifier.lower()
    ]

    assert not offending, (
        f"ReportService.{method_name}: a logger call references {offending} — "
        "raw images/prompts/URLs/secrets must never be logged (PHASE2_ARCHITECTURE.md §25)"
    )
