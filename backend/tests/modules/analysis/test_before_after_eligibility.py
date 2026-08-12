"""Tests for `determine_eligible_features` (P2-BA-001)."""

from app.core.report_features import REPORT_FEATURES
from app.modules.analysis.before_after_eligibility import (
    ELIGIBLE_TRANSFORMATION_FEATURES,
    determine_eligible_features,
)


class TestEligibleTransformationFeatures:
    def test_is_a_strict_subset_of_all_eleven_features(self) -> None:
        assert ELIGIBLE_TRANSFORMATION_FEATURES < set(REPORT_FEATURES)


class TestDetermineEligibleFeatures:
    def test_none_content_returns_empty(self) -> None:
        assert determine_eligible_features(None) == []

    def test_empty_content_returns_empty(self) -> None:
        assert determine_eligible_features({}) == []

    def test_never_returns_all_eleven_by_default(self) -> None:
        content = {feature: {"recommendations": ["Do something."]} for feature in REPORT_FEATURES}

        result = determine_eligible_features(content)

        assert set(result) != set(REPORT_FEATURES)
        assert set(result) <= ELIGIBLE_TRANSFORMATION_FEATURES

    def test_ineligible_feature_with_a_recommendation_is_excluded(self) -> None:
        content = {"nose": {"recommendations": ["Consider a different angle."]}}

        assert determine_eligible_features(content) == []

    def test_eligible_feature_without_a_recommendation_is_excluded(self) -> None:
        content = {"hair": {"summary": "Thick and healthy."}}

        assert determine_eligible_features(content) == []

    def test_eligible_feature_with_empty_recommendations_list_is_excluded(self) -> None:
        content = {"hair": {"recommendations": []}}

        assert determine_eligible_features(content) == []

    def test_eligible_feature_with_blank_only_recommendations_is_excluded(self) -> None:
        content = {"hair": {"recommendations": ["   ", ""]}}

        assert determine_eligible_features(content) == []

    def test_exactly_two_eligible_features_yields_exactly_two(self) -> None:
        content = {
            "hair": {"recommendations": ["Try a shorter cut."]},
            "jaw": {"recommendations": ["Consider grooming your beard line."]},
            "eyes": {"recommendations": ["Get more sleep."]},  # ineligible feature
            "skin": {"summary": "Even tone."},  # eligible feature, no recommendation
        }

        result = determine_eligible_features(content)

        assert set(result) == {"hair", "jaw"}

    def test_recommendations_as_a_single_string_is_accepted(self) -> None:
        content = {"skin": {"recommendations": "Use SPF daily."}}

        assert determine_eligible_features(content) == ["skin"]

    def test_returns_features_in_report_features_order(self) -> None:
        content = {
            feature: {"recommendations": ["x"]} for feature in ("skin", "hair", "chin", "brows")
        }

        result = determine_eligible_features(content)

        assert result == [f for f in REPORT_FEATURES if f in result]
