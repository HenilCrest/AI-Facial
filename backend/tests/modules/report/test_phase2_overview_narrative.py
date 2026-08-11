"""Unit tests for Phase 2 Overview/Introduction context assembly (P2-RPT-006)."""

from app.modules.report.phase2_overview_narrative import assemble_overview_context


class TestAssembleOverviewContext:
    def test_includes_the_required_multiple_validated_facial_views_statement(self) -> None:
        context = assemble_overview_context(80.0, "High", ["jaw"], {"q_gender": "Female"})

        assert "multiple validated facial views" in context["multi_pose_evidence_statement"]

    def test_includes_all_eleven_feature_areas_statement(self) -> None:
        context = assemble_overview_context(None, None, None, {})

        for area in (
            "Hair",
            "Brows",
            "Eyes",
            "Nose",
            "Cheeks",
            "Jaw",
            "Lips",
            "Chin",
            "Skin",
            "Neck",
            "Ears",
        ):
            assert area in context["report_feature_areas_statement"]

    def test_carries_overall_score_context_read_only(self) -> None:
        context = assemble_overview_context(80.0, "High", ["jaw", "eyes"], {})

        assert context["overall_score_context"] == {
            "overall_score": 80.0,
            "overall_confidence": "High",
            "overall_score_contributing_features": ["jaw", "eyes"],
        }

    def test_missing_overall_score_never_becomes_a_placeholder(self) -> None:
        context = assemble_overview_context(None, None, None, {})

        assert context["overall_score_context"]["overall_score"] is None

    def test_carries_questionnaire_context(self) -> None:
        context = assemble_overview_context(None, None, None, {"q_gender": "Female"})

        assert context["questionnaire_context"] == {"q_gender": "Female"}
