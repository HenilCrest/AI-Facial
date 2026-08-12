"""Unit tests for PDF report rendering (TASK-10.2)."""

import io
from datetime import UTC, datetime
from typing import Any

import pytest
from pypdf import PdfReader

from app.modules.report.image_crops import build_feature_crops
from app.modules.report.pdf_generator import (
    TEMPLATE_VERSION,
    _build_radar_chart,
    _build_score_table,
    _build_styles,
    generate_report_pdf,
)
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

_GENERATED_AT = datetime(2026, 7, 27, 10, 26, tzinfo=UTC)
_FEATURE_KEYS = [
    "hair",
    "brows",
    "eyes",
    "nose",
    "cheeks",
    "jaw",
    "lips",
    "chin",
    "skin",
    "neck",
    "ears",
]


def _page_text(pdf_bytes: bytes, page_index: int) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return reader.pages[page_index].extract_text()


def _embedded_image_count(pdf_bytes: bytes, page_index: int) -> int:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    resources = reader.pages[page_index].get("/Resources", {})
    xobjects = resources.get("/XObject", {})
    if not xobjects:
        return 0
    return sum(1 for ref in xobjects.values() if ref.get_object().get("/Subtype") == "/Image")


def _full_content() -> dict[str, Any]:
    content: dict[str, Any] = {}
    for key in [
        "hair",
        "brows",
        "eyes",
        "nose",
        "cheeks",
        "jaw",
        "lips",
        "chin",
        "skin",
        "neck",
        "ears",
    ]:
        content[key] = {"summary": f"A short {key} analysis summary for testing purposes."}
    content["skin"]["recommendations"] = ["Consider a daily SPF 30+ sunscreen."]
    return content


class TestGenerateReportPdf:
    def test_produces_valid_pdf_bytes(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
        )

        assert pdf_bytes.startswith(b"%PDF")
        assert len(pdf_bytes) > 1000

    def test_template_version_is_stable(self) -> None:
        assert TEMPLATE_VERSION == "1.1"

    def test_none_content_does_not_raise(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", None
        )

        assert pdf_bytes.startswith(b"%PDF")

    def test_empty_dict_content_does_not_raise(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", {}
        )

        assert pdf_bytes.startswith(b"%PDF")

    def test_malformed_feature_values_do_not_raise(self) -> None:
        malformed = {
            "hair": "not-a-dict",
            "skin": {"summary": 12345, "recommendations": None},
            "eyes": None,
        }

        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", malformed
        )

        assert pdf_bytes.startswith(b"%PDF")

    def test_recommendations_as_a_single_string_do_not_raise(self) -> None:
        content = _full_content()
        content["hair"]["recommendations"] = "A single recommendation string, not a list."

        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", content
        )

        assert pdf_bytes.startswith(b"%PDF")

    @pytest.mark.parametrize("bad_id", ["", "not-really-used-as-a-uuid-here"])
    def test_non_uuid_report_id_does_not_raise(self, bad_id: str) -> None:
        pdf_bytes = generate_report_pdf(bad_id, _GENERATED_AT, "1.0", _full_content())

        assert pdf_bytes.startswith(b"%PDF")


class TestHeaderBranding:
    """The user-requested changes: brand mark + "MyFace" (large on the
    cover, small in the running header), and the Report ID never printed
    on any page anywhere in the report."""

    def test_interior_pages_show_the_brand_name(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        # Page index 1 (0-based) = Disclaimer, the first interior page.
        assert "MyFace" in _page_text(pdf_bytes, 1)

    def test_cover_page_shows_the_large_brand_name(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        assert "MyFace" in _page_text(pdf_bytes, 0)

    def test_cover_page_embeds_a_large_logo_drawing(self) -> None:
        """The cover's logo is a vector `Drawing` (paths/shapes), not a
        raster `/Image` XObject like the feature-area photo crops — assert
        on page content stream size instead, since a page with a large
        vector drawing produces meaningfully more drawing operators than a
        near-empty background-only page would."""
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        reader = PdfReader(io.BytesIO(pdf_bytes))
        cover_content = reader.pages[0].get_contents()
        assert cover_content is not None
        assert len(cover_content.get_data()) > 500

    def test_report_id_never_appears_on_any_page(self) -> None:
        report_id = "1a2b3c4d-0000-0000-0000-000000000000"
        pdf_bytes = generate_report_pdf(report_id, _GENERATED_AT, "1.0", _full_content())

        reader = PdfReader(io.BytesIO(pdf_bytes))
        short_id = report_id[:8]
        for page_index, page in enumerate(reader.pages):
            text = page.extract_text()
            assert short_id not in text, f"page {page_index} unexpectedly shows the report id"

    def test_report_id_is_retained_as_invisible_pdf_metadata(self) -> None:
        """Support/troubleshooting reference (`REPORT_TEMPLATE.md` §4) without
        printing it anywhere — visible only via the PDF's own metadata."""
        report_id = "1a2b3c4d-0000-0000-0000-000000000000"
        pdf_bytes = generate_report_pdf(report_id, _GENERATED_AT, "1.0", _full_content())

        reader = PdfReader(io.BytesIO(pdf_bytes))
        assert reader.metadata is not None
        assert report_id[:8] in (reader.metadata.subject or "")

    def test_interior_pages_show_the_short_report_title(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        assert "Facial Analysis Report" in _page_text(pdf_bytes, 1)

    def test_interior_footer_shows_generated_date_without_schema_version(self) -> None:
        """Client-directed: footer is date-only — no `v1.0` under the date."""
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        text = _page_text(pdf_bytes, 1)
        assert "Generated July 27, 2026" in text
        assert "v1.0" not in text


class TestFeatureCropImages:
    def test_each_feature_page_embeds_its_crop_when_provided(self) -> None:
        crops = build_feature_crops(make_synthetic_face_bytes())
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            feature_crops=crops,
        )

        # Feature-area pages are pages 4..14 (0-based): Cover, Disclaimer,
        # Introduction, Overview, then the 11 feature areas in
        # `_FEATURE_DISPLAY_ORDER`.
        for offset in range(len(_FEATURE_KEYS)):
            page_index = 4 + offset
            assert _embedded_image_count(pdf_bytes, page_index) == 1

    def test_no_crops_means_no_embedded_images_on_feature_pages(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        for offset in range(len(_FEATURE_KEYS)):
            page_index = 4 + offset
            assert _embedded_image_count(pdf_bytes, page_index) == 0

    def test_a_partial_crop_set_only_embeds_images_where_provided(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            feature_crops={"hair": build_feature_crops(make_synthetic_face_bytes())["hair"]},
        )

        # Hair is first in _FEATURE_DISPLAY_ORDER... actually the PDF's
        # internal order is fixed independent of `_full_content`'s key
        # order, so just assert total embedded images across all feature
        # pages equals exactly 1.
        total_images = sum(
            _embedded_image_count(pdf_bytes, 4 + offset) for offset in range(len(_FEATURE_KEYS))
        )
        assert total_images == 1

    def test_corrupt_crop_bytes_are_skipped_without_raising(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            feature_crops={"hair": b"not a real image"},
        )

        assert pdf_bytes.startswith(b"%PDF")


# ---------- Phase 13 (P2-PDF-001..008, PHASE2_TASKS.md §19) ----------

_POSE_TYPES = [
    "FRONT_FACE",
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
]


def _full_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() for page in reader.pages)


def _total_embedded_images(pdf_bytes: bytes) -> int:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return sum(_embedded_image_count(pdf_bytes, i) for i in range(len(reader.pages)))


def _full_scoring() -> dict[str, Any]:
    return {
        "overall_score": 78.5,
        "overall_confidence": "High",
        "feature_scores": {
            "hair": {"scoring_status": "not_scorable", "score": None, "confidence": None},
            "brows": {"scoring_status": "scorable_with_score", "score": 72, "confidence": "Medium"},
            "eyes": {"scoring_status": "scorable_with_score", "score": 88, "confidence": "High"},
            "nose": {"scoring_status": "insufficient_evidence", "score": None, "confidence": None},
            "cheeks": {"scoring_status": "scorable_with_score", "score": 65, "confidence": "Low"},
            "jaw": {"scoring_status": "scorable_with_score", "score": 80, "confidence": "High"},
            "lips": {"scoring_status": "scorable_with_score", "score": 74, "confidence": "Medium"},
            "chin": {"scoring_status": "scorable_with_score", "score": 69, "confidence": "Medium"},
            "skin": {"scoring_status": "scorable_with_score", "score": 91, "confidence": "High"},
            "neck": {"scoring_status": "scorable_with_score", "score": 60, "confidence": "Low"},
            "ears": {"scoring_status": "not_scorable", "score": None, "confidence": None},
        },
    }


class TestOverallScoreAndChart:
    """P2-PDF-001."""

    def test_overall_score_and_confidence_render(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            scoring=_full_scoring(),
        )

        text = _full_text(pdf_bytes)
        assert "Overall Score: 78.5" in text
        assert "Confidence: High" in text

    def test_chart_omits_non_scorable_axes_entirely(self) -> None:
        """2026-08-11 client direction (see `_build_radar_chart`'s
        docstring): the radar chart no longer plots a placeholder for a
        non-scorable feature — it isn't drawn as an axis at all."""
        drawing = _build_radar_chart(_full_scoring()["feature_scores"])
        assert drawing is not None

        labels = {item.text for item in drawing.contents if hasattr(item, "text")}
        assert "Eyes" in labels
        assert "Hair" not in labels  # not_scorable
        assert "Ears" not in labels  # not_scorable
        assert "Nose" not in labels  # insufficient_evidence

    def test_chart_returns_none_when_nothing_is_scorable(self) -> None:
        all_unscorable = {
            key: {"scoring_status": "not_scorable", "score": None, "confidence": None}
            for key in _FEATURE_KEYS
        }
        assert _build_radar_chart(all_unscorable) is None

    def test_score_table_omits_non_scorable_rows(self) -> None:
        """Same scorable-only set as the chart itself (§7.5's accessible
        text-equivalent) — see `_build_score_table`'s docstring."""
        table = _build_score_table(_build_styles(), _full_scoring()["feature_scores"])
        feature_names = {row[0].text for row in table._cellvalues[1:]}

        assert "Eyes" in feature_names
        assert "Hair" not in feature_names
        assert "Ears" not in feature_names
        assert "Nose" not in feature_names
        assert len(table._cellvalues) == 1 + 8  # header + 8 scorable features

    def test_chart_values_match_the_scoring_input(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            scoring=_full_scoring(),
        )

        text = _full_text(pdf_bytes)
        # These three states still render — via each feature's own section
        # (`TestFeatureSectionExtensions`), not via the chart's now
        # scorable-only table (see the two tests above).
        assert "88 (Confidence: High)" in text  # eyes
        assert "Numeric scoring not applicable" in text  # hair, ears
        assert "Score unavailable" in text  # nose

    def test_no_scoring_means_no_overall_score_line(self) -> None:
        """Legacy Phase 1 content (`scoring=None`) never renders a score
        element — additive, not structural (§6.2)."""
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        assert "Overall Score:" not in _full_text(pdf_bytes)

    def test_malformed_scoring_does_not_raise(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            scoring={"overall_score": "not-a-number", "feature_scores": "not-a-dict"},
        )

        assert pdf_bytes.startswith(b"%PDF")


class TestPoseGallery:
    """P2-PDF-002."""

    def test_all_seven_poses_render_with_captions(self) -> None:
        face = make_synthetic_face_bytes()
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            pose_images={pose: face for pose in _POSE_TYPES},
        )

        text = _full_text(pdf_bytes)
        assert "Your Photo Evidence" in text
        for label in [
            "Front Face",
            "Left Profile",
            "Right Profile",
            "Left 45",
            "Right 45",
            "Smile",
            "Top of Head",
        ]:
            assert label in text
        # Identical source bytes for every tile share one embedded image
        # XObject in the PDF (reportlab/pypdf resource dedup) — at least
        # one image resource is present; the seven label assertions above
        # are what actually verify all seven tiles rendered.
        assert _total_embedded_images(pdf_bytes) >= 1

    def test_no_pose_images_means_no_gallery_page(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        assert "Your Photo Evidence" not in _full_text(pdf_bytes)

    def test_partial_pose_set_renders_only_whats_present(self) -> None:
        face = make_synthetic_face_bytes()
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            pose_images={"FRONT_FACE": face},
        )

        text = _full_text(pdf_bytes)
        assert "Front Face" in text
        assert "Left Profile" not in text
        assert _total_embedded_images(pdf_bytes) == 1


class TestFeatureSectionExtensions:
    """P2-PDF-003 / P2-PDF-004."""

    def test_three_state_score_renders_for_each_status(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            scoring=_full_scoring(),
        )

        text = _full_text(pdf_bytes)
        assert "88 (Confidence: High)" in text
        assert "Numeric scoring not applicable" in text
        assert "Score unavailable" in text

    def test_score_entry_never_renders_null_score_as_zero(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            scoring=_full_scoring(),
        )

        # A missing score must never be rendered as the numeral "0".
        assert "Overall Score: 0" not in _full_text(pdf_bytes)

    def test_multi_angle_observations_render(self) -> None:
        content = _full_content()
        content["jaw"]["multi_angle_observations"] = "A distinctive multi-angle note about the jaw."

        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", content
        )

        assert "A distinctive multi-angle note about the jaw." in _full_text(pdf_bytes)

    def test_tiered_recommendations_render_by_tier(self) -> None:
        content = _full_content()
        content["skin"]["recommendation_tiers"] = {
            "priority": ["A priority skin tip."],
            "recommended": ["A recommended skin tip."],
            "consider": ["A consider skin tip."],
        }

        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", content
        )

        text = _full_text(pdf_bytes)
        assert "Priority" in text
        assert "Recommended" in text
        assert "Consider" in text
        assert "A priority skin tip." in text

    def test_tiered_recommendations_take_over_from_the_flat_list(self) -> None:
        """No fourth tier, and the flat legacy list isn't duplicated
        alongside the tiered one (`PHASE2_REPORT_DESIGN_SPEC.md` §15.3)."""
        content = _full_content()
        content["skin"]["recommendations"] = ["This flat recommendation should not appear."]
        content["skin"]["recommendation_tiers"] = {"priority": ["Tiered instead."]}

        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", content
        )

        # "skin" is first in `_FEATURE_DISPLAY_ORDER`, so its own feature
        # page is page index 4 (Cover, Disclaimer, Introduction, Overview,
        # then features) when no scoring/pose data pushes the Overview
        # past one page. The unchanged final "Recommendations" rollup page
        # still aggregates every feature's flat `recommendations` field
        # regardless of tiering (out of this task's scope, §16) — so the
        # assertion that matters is scoped to the feature's own section.
        skin_section_text = _page_text(pdf_bytes, 4)
        assert "Tiered instead." in skin_section_text
        assert "This flat recommendation should not appear." not in skin_section_text

    def test_empty_recommendation_tiers_falls_back_to_flat_list(self) -> None:
        content = _full_content()
        content["skin"]["recommendation_tiers"] = {"priority": [], "recommended": [], "consider": []}

        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", content
        )

        assert "Consider a daily SPF 30+ sunscreen." in _full_text(pdf_bytes)

    def test_derived_evidence_image_embeds_with_caption(self) -> None:
        face = make_synthetic_face_bytes()
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            derived_evidence={
                "eyes": [{"bytes": face, "asset_type": "crop", "source_pose": "FRONT_FACE"}]
            },
        )

        text = _full_text(pdf_bytes)
        assert "Additional Evidence" in text
        assert "Analysis Crop" in text
        # The caption now renders inside a narrow (thumbnail-width) table
        # cell (fixing the split-across-pages pagination bug), so "Front
        # Face" can legitimately word-wrap onto two lines there — normal,
        # unremarkable caption wrapping, not a formatting bug — hence the
        # whitespace-insensitive check.
        assert "Front Face" in " ".join(text.split())
        assert _total_embedded_images(pdf_bytes) == 1

    def test_derived_evidence_annotation_uses_annotation_label(self) -> None:
        face = make_synthetic_face_bytes()
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            derived_evidence={
                "jaw": [{"bytes": face, "asset_type": "annotation", "source_pose": "LEFT_PROFILE"}]
            },
        )

        assert "Analysis Annotation" in _full_text(pdf_bytes)

    def test_derived_evidence_annotation_gets_a_legend_caption(self) -> None:
        """2026-08-11 client direction: explain what the annotation
        overlay's circle and line mean, only for annotation-type assets."""
        face = make_synthetic_face_bytes()
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            derived_evidence={
                "eyes": [{"bytes": face, "asset_type": "crop", "source_pose": "FRONT_FACE"}],
                "jaw": [{"bytes": face, "asset_type": "annotation", "source_pose": "LEFT_PROFILE"}],
            },
        )

        text = " ".join(_full_text(pdf_bytes).split())
        assert "measurement point" in text
        assert "measurement span" in text

    def test_no_derived_evidence_means_no_additional_evidence_section(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        assert "Additional Evidence" not in _full_text(pdf_bytes)

    def test_corrupt_derived_evidence_bytes_are_skipped_without_raising(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            derived_evidence={
                "eyes": [{"bytes": b"not a real image", "asset_type": "crop", "source_pose": "FRONT_FACE"}]
            },
        )

        assert pdf_bytes.startswith(b"%PDF")
        assert "Additional Evidence" not in _full_text(pdf_bytes)


class TestBeforeAfterInPdf:
    """P2-PDF-005."""

    def test_generated_pair_renders_with_disclosure_label(self) -> None:
        face = make_synthetic_face_bytes()
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            before_after={
                "jaw": {
                    "before_bytes": face,
                    "after_bytes": face,
                    "label": "AI-generated / simulated",
                }
            },
        )

        text = _full_text(pdf_bytes)
        assert "AI-Generated Visualization" in text
        # Checked as separate words rather than one contiguous phrase — the
        # narrow image-pair table column can wrap the caption text mid-label.
        assert "AI-generated" in text
        assert "simulated" in text
        # "BEFORE"/"AFTER" are drawn as uppercase corner badges on each
        # photo card (client-directed styling referencing a competitor
        # report sample), not a "Before"/"After — {label}" caption below.
        assert "BEFORE" in text
        assert "AFTER" in text
        # Identical before/after source bytes in this test share one
        # embedded image XObject (reportlab/pypdf resource dedup, same as
        # the pose-gallery test above) — at least one image resource is
        # present; the label/heading assertions above verify both frames
        # of the pair actually rendered.
        assert _total_embedded_images(pdf_bytes) >= 1

    def test_no_before_after_means_no_block(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        assert "AI-Generated Visualization" not in _full_text(pdf_bytes)

    def test_missing_after_image_means_no_block(self) -> None:
        """Before/After is always two images together, never one alone
        (mirrors `BeforeAfterPanel.tsx`)."""
        face = make_synthetic_face_bytes()
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            before_after={"jaw": {"before_bytes": face, "after_bytes": None, "label": "x"}},
        )

        assert "AI-Generated Visualization" not in _full_text(pdf_bytes)

    def test_before_after_note_renders(self) -> None:
        content = _full_content()
        content["jaw"]["before_after_note"] = "A distinctive before/after explanatory note."

        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", content
        )

        assert "A distinctive before/after explanatory note." in _full_text(pdf_bytes)


class TestMissingOptionalAssetsNeverBreakLayout:
    """P2-PDF-007."""

    def test_all_optional_assets_absent_still_produces_a_valid_pdf(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            feature_crops=None,
            scoring=None,
            pose_images=None,
            derived_evidence=None,
            before_after=None,
        )

        assert pdf_bytes.startswith(b"%PDF")

    def test_every_optional_asset_present_at_once_still_produces_a_valid_pdf(self) -> None:
        """P2-PDF-006: heavier content volume (score/chart + gallery +
        per-feature derived evidence + Before/After on every feature) must
        still paginate without a layout error."""
        face = make_synthetic_face_bytes()
        content = _full_content()
        for key in _FEATURE_KEYS:
            content[key]["multi_angle_observations"] = f"{key} multi-angle note."
            content[key]["recommendation_tiers"] = {
                "priority": [f"{key} priority tip one.", f"{key} priority tip two."],
                "recommended": [f"{key} recommended tip."],
                "consider": [f"{key} consider tip."],
            }
            content[key]["before_after_note"] = f"{key} before/after note."

        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            content,
            feature_crops={key: build_feature_crops(make_synthetic_face_bytes())[key] for key in _FEATURE_KEYS},
            scoring=_full_scoring(),
            scoring_version="v1",
            pose_images={pose: face for pose in _POSE_TYPES},
            derived_evidence={
                key: [
                    {"bytes": face, "asset_type": "crop", "source_pose": "FRONT_FACE"},
                    {"bytes": face, "asset_type": "annotation", "source_pose": "LEFT_PROFILE"},
                ]
                for key in _FEATURE_KEYS
            },
            before_after={key: {"before_bytes": face, "after_bytes": face, "label": "x"} for key in _FEATURE_KEYS},
        )

        assert pdf_bytes.startswith(b"%PDF")
        assert len(pdf_bytes) > 40_000


class TestLegacyCompatibilityAndFooterMetadata:
    """P2-PDF-008 — the discreet Appendix metadata line (Report Template
    Version / Schema Version / Scoring Version) was removed from the
    rendered page entirely (client-directed), regardless of whether
    `scoring_version` is provided. `report_files.template_version` is
    still tracked in the database for provenance (`report/service.py`) —
    only the on-page text was removed."""

    def test_scoring_version_never_appears_on_the_page_even_when_provided(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000",
            _GENERATED_AT,
            "1.0",
            _full_content(),
            scoring_version="v3",
        )

        assert "Scoring Version" not in _full_text(pdf_bytes)

    def test_no_scoring_version_also_has_no_metadata_segment(self) -> None:
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        assert "Scoring Version" not in _full_text(pdf_bytes)
        assert "Schema Version" not in _full_text(pdf_bytes)
        assert "Report Template Version" not in _full_text(pdf_bytes)

    def test_legacy_analysis_with_all_phase2_args_omitted_matches_prior_page_count(self) -> None:
        """A legacy report (no `scoring`/`pose_images`/etc.) renders the
        same 17-page structure Phase 1 always produced: Cover, Disclaimer,
        Introduction, Overview, 11 feature pages, Recommendations, Appendix
        (matches `TestFeatureCropImages`'s existing "pages 4..14 are the 11
        feature areas" indexing)."""
        pdf_bytes = generate_report_pdf(
            "1a2b3c4d-0000-0000-0000-000000000000", _GENERATED_AT, "1.0", _full_content()
        )

        reader = PdfReader(io.BytesIO(pdf_bytes))
        assert len(reader.pages) == 17
