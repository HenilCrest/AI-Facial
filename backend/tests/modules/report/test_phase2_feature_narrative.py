"""Unit tests for Phase 2 per-feature narrative orchestration and evidence
traceability (P2-RPT-005, P2-RPT-009)."""

from app.core.report_features import REPORT_FEATURES
from app.modules.report.phase2_feature_narrative import (
    FeatureNarrativeContext,
    assemble_feature_narrative_contexts,
    generate_feature_narratives,
    verify_evidence_traceability,
)


class _FakeClient:
    """A minimal `SupportsGenerate` stand-in — a fixed response, or a sequence
    of responses/exceptions consumed one per call, matching the
    `report.enrichment` test convention."""

    def __init__(self, responses: list[object]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def generate(self, prompt_text: str) -> str:
        self.calls += 1
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        assert isinstance(response, str)
        return response


def _feature_scores(**overrides: dict) -> dict:
    base = {
        feature: {
            "scoring_status": "scorable_with_score",
            "score": 70.0,
            "confidence": "Medium",
            "signals": ["symmetry"],
            "measurements_used": [f"{feature}-1"],
            "poses_used": ["FRONT_FACE"],
            "explanation_inputs": {"reason": "example"},
        }
        for feature in REPORT_FEATURES
    }
    base.update(overrides)
    return base


class TestAssembleFeatureNarrativeContexts:
    def test_all_eleven_features_always_present(self) -> None:
        contexts = assemble_feature_narrative_contexts(_feature_scores(), {"q_gender": "Female"})

        assert set(contexts.keys()) == set(REPORT_FEATURES)

    def test_present_even_when_feature_scores_is_none(self) -> None:
        contexts = assemble_feature_narrative_contexts(None, None)

        assert set(contexts.keys()) == set(REPORT_FEATURES)
        for context in contexts.values():
            assert context.scoring_status is None
            assert context.score is None

    def test_present_even_for_a_missing_individual_feature(self) -> None:
        scores = _feature_scores()
        del scores["ears"]

        contexts = assemble_feature_narrative_contexts(scores, {})

        assert "ears" in contexts
        assert contexts["ears"].scoring_status is None

    def test_shares_questionnaire_context_across_features(self) -> None:
        contexts = assemble_feature_narrative_contexts(_feature_scores(), {"q_gender": "Female"})

        for context in contexts.values():
            assert context.questionnaire_context == {"q_gender": "Female"}


class TestGenerateFeatureNarratives:
    def test_invokes_the_generator_once_per_feature(self) -> None:
        contexts = assemble_feature_narrative_contexts(_feature_scores(), {})
        client = _FakeClient(["narrative text"] * len(REPORT_FEATURES))

        results = generate_feature_narratives(client, contexts, sleep=lambda _: None)

        assert client.calls == len(REPORT_FEATURES)
        assert set(results.keys()) == set(REPORT_FEATURES)

    def test_retries_once_then_succeeds(self) -> None:
        contexts = {"hair": next(iter(assemble_feature_narrative_contexts(_feature_scores(), {}).values()))}
        client = _FakeClient([RuntimeError("boom"), "recovered narrative"])

        results = generate_feature_narratives(client, contexts, sleep=lambda _: None)

        assert results["hair"] == "recovered narrative"
        assert client.calls == 2

    def test_a_single_feature_failure_degrades_to_none_without_raising(self) -> None:
        contexts = assemble_feature_narrative_contexts(_feature_scores(), {})
        # Two failures for "hair" (first key iterated), one success each for the rest.
        responses: list[object] = [RuntimeError("boom"), RuntimeError("boom again")]
        responses += ["narrative text"] * (len(REPORT_FEATURES) - 1)
        client = _FakeClient(responses)

        results = generate_feature_narratives(client, contexts, sleep=lambda _: None)

        assert results["hair"] is None
        assert all(results[feature] is not None for feature in REPORT_FEATURES if feature != "hair")


class TestVerifyEvidenceTraceability:
    def test_passes_when_narrative_references_a_used_pose(self) -> None:
        context = FeatureNarrativeContext(
            feature="jaw",
            scoring_status="scorable_with_score",
            score=70.0,
            confidence="Medium",
            signals=[],
            measurements_used=[],
            explanation_inputs={},
            poses_used=["FRONT_FACE", "LEFT_PROFILE"],
            questionnaire_context={},
        )
        narratives = {"jaw": "Most visible in the front face and left profile views."}

        assert verify_evidence_traceability({"jaw": context}, narratives) == {"jaw": True}

    def test_fails_when_narrative_references_no_used_pose(self) -> None:
        context = FeatureNarrativeContext(
            feature="jaw",
            scoring_status="scorable_with_score",
            score=70.0,
            confidence="Medium",
            signals=[],
            measurements_used=[],
            explanation_inputs={},
            poses_used=["FRONT_FACE"],
            questionnaire_context={},
        )
        narratives = {"jaw": "A generic observation with no pose reference."}

        assert verify_evidence_traceability({"jaw": context}, narratives) == {"jaw": False}

    def test_trivially_passes_when_no_poses_were_used(self) -> None:
        context = FeatureNarrativeContext(
            feature="ears",
            scoring_status=None,
            score=None,
            confidence=None,
            signals=[],
            measurements_used=[],
            explanation_inputs={},
            poses_used=[],
            questionnaire_context={},
        )

        assert verify_evidence_traceability({"ears": context}, {"ears": None}) == {"ears": True}

    def test_fails_when_generation_produced_nothing_but_poses_were_expected(self) -> None:
        context = FeatureNarrativeContext(
            feature="nose",
            scoring_status="scorable_with_score",
            score=60.0,
            confidence="Low",
            signals=[],
            measurements_used=[],
            explanation_inputs={},
            poses_used=["FRONT_FACE"],
            questionnaire_context={},
        )

        assert verify_evidence_traceability({"nose": context}, {"nose": None}) == {"nose": False}
