"""Unit tests for PDF report rendering (TASK-10.2)."""

import io
from datetime import UTC, datetime

import pytest
from pypdf import PdfReader

from app.modules.report.image_crops import build_feature_crops
from app.modules.report.pdf_generator import (
    TEMPLATE_VERSION,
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
    return sum(
        1 for ref in xobjects.values() if ref.get_object().get("/Subtype") == "/Image"
    )


def _full_content() -> dict:
    content = {}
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
