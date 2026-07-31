"""PDF report generation service (TASK-10.2).

Renders the persisted `facial_analyses.analysis_content` into a branded,
downloadable PDF, per `ARCHITECTURE.md` §4.8 and the content/design
contracts in `docs/report/REPORT_TEMPLATE.md` / `REPORT_DESIGN_SPEC.md`.
PDF generation always reads from the same persisted analysis content the
on-screen report (`GET /api/v1/reports/{id}`) shows — never a separately
regenerated analysis (`API_SPEC.md` §8.13's business rule).

Schema note: the AI Report Generation stage (Phase 8, `analysis/ai/schema.py`)
currently guarantees only a `summary` string per feature area — the richer
optional fields `REPORT_TEMPLATE.md` §6 describes (`score`, `observations`,
`strengths`, `weaknesses`, `recommendations`, `confidence`) are not yet
produced by that stage's prompt/schema, and extending it is out of this
module's scope (`CLAUDE.md` §10 — don't redesign an already-approved
contract while implementing an unrelated task). Every section below reads
each optional field defensively via `.get()` and renders only what's
actually present, degrading gracefully rather than fabricating a finding
(`REPORT_TEMPLATE.md` §12) — this needs no change if Phase 8's schema is
ever extended to produce the fuller field set.

This defensive design is also exactly why `report/enrichment.py` (the
optional local-model content-enrichment layer, `REPORT_DATA_MAPPING.md`
§3.7) needed zero changes here to be consumed: the `analysis_content` this
module receives is a plain `Mapping`, and the caller (`report/service.py`)
decides whether that's the persisted Phase 8 output or an enriched
version of it — this function has no way to tell the difference, by design.

Design values (colors, type sizes, spacing) implement the *role-based*
system `REPORT_DESIGN_SPEC.md` §4/§5 defines; exact values are explicitly
left as "an implementation decision" by that document, chosen once here.
"""

import io
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from reportlab.graphics.shapes import Circle, Drawing, Ellipse, Line, Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as reportlab_canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus import (
    Image as RLImage,
)

# Bumped 1.0 -> 1.1 for the per-feature-area photo crop + header-branding
# change (REPORT_DESIGN_SPEC.md §19 v1.1 entry) — REPORT_TEMPLATE.md §14:
# "changes to... the feature-section template constitute a Template
# Version change," and the new Image field in §6 is exactly that.
TEMPLATE_VERSION = "1.1"

PAGE_WIDTH, PAGE_HEIGHT = LETTER
_MARGIN = 0.9 * inch

# Brand name shown throughout (frontend/src/components/layout/Header.tsx's
# "MyFace" wordmark). Report ID is never printed anywhere in the rendered
# report — retained only as invisible PDF document metadata (`_render`'s
# `subject=`) for support/troubleshooting reference (`REPORT_TEMPLATE.md` §4).
_BRAND_NAME = "MyFace"
_REPORT_TITLE_SHORT = "Facial Analysis Report"

_MAX_IMAGE_WIDTH = 2.3 * inch
_MAX_IMAGE_HEIGHT = 1.9 * inch

# Large on the cover (REPORT_DESIGN_SPEC.md §3.2: "sized as the single
# largest brand element on the page"); small in the running header (§8).
_COVER_LOGO_SIZE = 108
_HEADER_LOGO_SIZE = 14


class ReportGenerationError(Exception):
    """Raised when PDF rendering fails for any reason.

    Never lets a raw rendering exception escape to the caller — the
    Report Service (TASK-10.4) catches exactly this type to mark the
    `report_files` row `failed` without touching `facial_analyses`
    (`ARCHITECTURE.md` §10's isolated-failure-domain rule).
    """


# Stable default feature-section reading order (`REPORT_TEMPLATE.md` §8.2,
# item 3's recommended tiebreaker order) — used verbatim. Per-user priority
# reordering from `q_concern_areas` is a further refinement this module
# doesn't implement; the fixed order is still spec-compliant on its own.
_FEATURE_DISPLAY_ORDER = [
    "skin",
    "hair",
    "eyes",
    "brows",
    "nose",
    "cheeks",
    "jaw",
    "chin",
    "lips",
    "neck",
    "ears",
]
_FEATURE_DISPLAY_NAMES = {
    "skin": "Skin",
    "hair": "Hair",
    "eyes": "Eyes",
    "brows": "Brows",
    "nose": "Nose",
    "cheeks": "Cheeks",
    "jaw": "Jaw",
    "chin": "Chin",
    "lips": "Lips",
    "neck": "Neck",
    "ears": "Ears",
}

# Color roles (REPORT_DESIGN_SPEC.md §4).
_INK = colors.HexColor("#2B2A28")
_ACCENT = colors.HexColor("#9C6B30")
_BACKGROUND = colors.HexColor("#FBF8F3")
_SLATE = colors.HexColor("#6B6862")
_MIST = colors.HexColor("#E4DFD6")

_DISCLAIMER_TEXT = (
    "This report is generated entirely by an automated, AI-based analysis of your "
    "submitted photo and questionnaire responses. It is not a medical diagnosis and "
    "has not been reviewed by a licensed professional. Findings are descriptive "
    "observations, not clinical conclusions. Where a finding suggests it may be worth "
    "discussing with a qualified professional, that is noted explicitly in context — "
    "this report never replaces professional consultation."
)
_CONFIDENTIALITY_NOTE = "Personal and confidential — generated for your individual use."


def generate_report_pdf(
    report_id: str,
    generated_at: datetime,
    schema_version: str,
    analysis_content: Mapping[str, Any] | None,
    feature_crops: Mapping[str, bytes] | None = None,
) -> bytes:
    """Render `analysis_content` into a complete report PDF and return its bytes.

    Args:
        report_id: The owning `facial_analyses.id`. Shown on the Cover
            page only — the running header identifies the product
            (`_BRAND_NAME`), not the report instance.
        generated_at: Timestamp shown on the cover/footer.
        schema_version: `facial_analyses.schema_version`, shown in the
            Appendix per `REPORT_TEMPLATE.md` §4/§14.
        analysis_content: The persisted, schema-validated analysis
            content. Anything other than a real mapping (e.g. `None`) is
            treated as empty rather than raising — the malformed-input
            failure path is a gracefully degraded document, not a crash.
        feature_crops: Optional per-feature-area photo crop, keyed like
            `analysis_content` (`report/image_crops.py`). A feature
            section with no matching key simply renders without an
            image — this is expected, not an error, whenever landmark
            detection couldn't run against the original photo.

    Raises:
        ReportGenerationError: Rendering failed for any reason.
    """
    content = analysis_content if isinstance(analysis_content, Mapping) else {}
    crops = feature_crops if isinstance(feature_crops, Mapping) else {}
    context = {
        "report_id": str(report_id)[:8],
        "generated_at": generated_at.strftime("%B %d, %Y"),
        "version": schema_version or "",
    }

    try:
        return _render(content, context, crops)
    except ReportGenerationError:
        raise
    except Exception as exc:  # noqa: BLE001 - intentional catch-all boundary
        raise ReportGenerationError(f"PDF rendering failed: {exc}") from exc


def _render(
    content: Mapping[str, Any], context: dict[str, str], crops: Mapping[str, bytes]
) -> bytes:
    buffer = io.BytesIO()
    styles = _build_styles()

    doc = BaseDocTemplate(
        buffer,
        pagesize=LETTER,
        topMargin=_MARGIN,
        bottomMargin=_MARGIN,
        leftMargin=_MARGIN,
        rightMargin=_MARGIN,
        title="Facial Analysis Report",
        # The report id is retained for support/troubleshooting reference
        # (`REPORT_TEMPLATE.md` §4) as PDF document metadata — visible via
        # "File > Properties" in a PDF viewer, never printed on any page
        # (per the user-requested change: no Report ID anywhere in the
        # rendered report body, cover included).
        subject=f"Report ID: {context['report_id']}",
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates(
        [
            PageTemplate(id="Cover", frames=[frame], onPage=_draw_cover_chrome),
            PageTemplate(
                id="Interior",
                frames=[frame],
                onPage=lambda c, d: _draw_interior_chrome(c, d, context),
            ),
        ]
    )

    story: list[Any] = []
    story += _build_cover(styles, context)
    story.append(NextPageTemplate("Interior"))
    story.append(PageBreak())
    story += _build_disclaimer(styles)
    story.append(PageBreak())
    story += _build_introduction(styles)
    story.append(PageBreak())
    story += _build_overview(styles, content)
    story.append(PageBreak())

    for key in _FEATURE_DISPLAY_ORDER:
        story += _build_feature_section(styles, key, content.get(key), crops.get(key))
        story.append(PageBreak())

    story += _build_recommendations(styles, content)
    story.append(PageBreak())
    story += _build_appendix(styles, context)

    doc.build(story, canvasmaker=_NumberedCanvas)
    return buffer.getvalue()


# ---------- Page chrome (REPORT_DESIGN_SPEC.md §7.1/§7.8, §8) ----------


def _draw_cover_chrome(canvas_obj: Any, _doc: Any) -> None:
    """Full-bleed background only — no header/footer on the cover page."""
    canvas_obj.saveState()
    canvas_obj.setFillColor(_BACKGROUND)
    canvas_obj.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    canvas_obj.restoreState()


def _draw_interior_chrome(canvas_obj: Any, _doc: Any, context: dict[str, str]) -> None:
    """Repeats identically on every interior page (print-optimization rule, §16).

    Header: brand logo + wordmark (left) — REPORT_DESIGN_SPEC.md §8's
    "Logo (mark only) | Header, left"; short report title (right) — its
    "Report title | Header, ... right | Short form only". The header
    deliberately never carries the report id: that table has no header
    row for it, and Report ID isn't printed anywhere in the report at all
    (it's invisible PDF document metadata only — see `_render`'s `subject=`).
    """
    canvas_obj.saveState()
    canvas_obj.setFillColor(_BACKGROUND)
    canvas_obj.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)

    header_y = PAGE_HEIGHT - 0.6 * inch
    logo_size = _HEADER_LOGO_SIZE
    _draw_logo_mark(canvas_obj, _MARGIN, header_y - 4, logo_size)
    canvas_obj.setFont("Helvetica-Bold", 10)
    canvas_obj.setFillColor(_INK)
    canvas_obj.drawString(_MARGIN + logo_size + 6, header_y, _BRAND_NAME)

    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColor(_SLATE)
    canvas_obj.drawRightString(PAGE_WIDTH - _MARGIN, header_y, _REPORT_TITLE_SHORT)
    canvas_obj.setStrokeColor(_MIST)
    canvas_obj.line(_MARGIN, header_y - 0.18 * inch, PAGE_WIDTH - _MARGIN, header_y - 0.18 * inch)

    footer_row1_y = 0.55 * inch
    footer_row2_y = 0.4 * inch
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColor(_SLATE)
    canvas_obj.drawString(_MARGIN, footer_row1_y, f"Generated {context['generated_at']}")
    canvas_obj.setFont("Helvetica", 7)
    canvas_obj.drawString(_MARGIN, footer_row2_y, f"v{context['version']}")
    canvas_obj.drawCentredString(PAGE_WIDTH / 2, footer_row2_y, _CONFIDENTIALITY_NOTE)
    canvas_obj.restoreState()


def _draw_logo_mark(canvas_obj: Any, x: float, y: float, size: float) -> None:
    """A simplified port of `frontend/src/components/layout/Logo.tsx`'s hand-
    authored mark (viewfinder corner brackets around a simple face
    silhouette) at header scale. Same motif, redrawn with reportlab's
    vector primitives rather than importing the SVG — there's no SVG
    rendering dependency anywhere else in this backend, and one 14pt mark
    doesn't justify adding one.
    """
    scale = size / 32.0

    def px(v: float) -> float:
        return x + v * scale

    def py(v: float) -> float:
        # SVG y grows downward; canvas y grows upward — flip within the box.
        return y + size - v * scale

    canvas_obj.saveState()
    canvas_obj.setStrokeColor(_ACCENT)
    canvas_obj.setLineWidth(max(0.6, 1.6 * scale))
    canvas_obj.setLineCap(1)

    arm = 6 * scale
    for cx, cy, dx, dy in (
        (px(3), py(3), 1, -1),
        (px(29), py(3), -1, -1),
        (px(3), py(29), 1, 1),
        (px(29), py(29), -1, 1),
    ):
        canvas_obj.line(cx, cy, cx + dx * arm, cy)
        canvas_obj.line(cx, cy, cx, cy + dy * arm)

    canvas_obj.setStrokeColor(_INK)
    canvas_obj.setLineWidth(max(0.5, 1.1 * scale))
    face_x1, face_y1 = px(10), py(10)
    face_x2, face_y2 = px(22), py(24)
    canvas_obj.ellipse(
        min(face_x1, face_x2), min(face_y1, face_y2), max(face_x1, face_x2), max(face_y1, face_y2)
    )

    canvas_obj.setFillColor(_INK)
    dot_r = max(0.4, 0.7 * scale)
    canvas_obj.circle(px(13.5), py(15), dot_r, stroke=0, fill=1)
    canvas_obj.circle(px(18.5), py(15), dot_r, stroke=0, fill=1)

    canvas_obj.setLineWidth(max(0.4, 0.9 * scale))
    path = canvas_obj.beginPath()
    path.moveTo(px(13), py(20.5))
    path.curveTo(px(14.4), py(19.7), px(17.6), py(19.7), px(19), py(20.5))
    canvas_obj.drawPath(path, stroke=1, fill=0)
    canvas_obj.restoreState()


def _logo_drawing(size: float) -> Drawing:
    """A flowable (`reportlab.graphics.shapes.Drawing`) version of the same
    mark `_draw_logo_mark` draws on the canvas — used for the large cover-
    page placement, where the surrounding content is normal flowable
    layout (so reportlab handles vertical spacing/centering), unlike the
    small interior-header mark, which repeats per-page via `onPage` and
    stays canvas-drawn there.
    """
    scale = size / 32.0

    def sx(v: float) -> float:
        return v * scale

    def sy(v: float) -> float:
        # SVG y grows downward; Drawing y grows upward — flip within the box.
        return size - v * scale

    drawing = Drawing(size, size)

    arm = 6 * scale
    stroke_w = max(0.6, 1.6 * scale)
    for cx, cy, dx, dy in (
        (sx(3), sy(3), 1, -1),
        (sx(29), sy(3), -1, -1),
        (sx(3), sy(29), 1, 1),
        (sx(29), sy(29), -1, 1),
    ):
        drawing.add(
            Line(cx, cy, cx + dx * arm, cy, strokeColor=_ACCENT, strokeWidth=stroke_w)
        )
        drawing.add(
            Line(cx, cy, cx, cy + dy * arm, strokeColor=_ACCENT, strokeWidth=stroke_w)
        )

    face_stroke = max(0.5, 1.1 * scale)
    drawing.add(
        Ellipse(
            sx(16),
            sy(17),
            6 * scale,
            7 * scale,
            strokeColor=_INK,
            strokeWidth=face_stroke,
            fillColor=None,
        )
    )

    dot_r = max(0.4, 0.7 * scale)
    drawing.add(Circle(sx(13.5), sy(15), dot_r, strokeColor=None, fillColor=_INK))
    drawing.add(Circle(sx(18.5), sy(15), dot_r, strokeColor=None, fillColor=_INK))

    smile = Path(strokeColor=_INK, strokeWidth=max(0.4, 0.9 * scale), fillColor=None)
    smile.moveTo(sx(13), sy(20.5))
    smile.curveTo(sx(14.4), sy(19.7), sx(17.6), sy(19.7), sx(19), sy(20.5))
    drawing.add(smile)

    return drawing


class _NumberedCanvas(reportlab_canvas.Canvas):  # type: ignore[misc]
    """Adds "Page X of Y" during `save()`, once the total is known.

    Every other piece of per-page chrome is drawn immediately by the
    `onPage` callbacks above; only the page-count portion of the footer
    needs deferring, since reportlab doesn't know the final count until
    the whole document has been built.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            if self._pageNumber > 1:  # cover page carries no footer/page number
                self._draw_page_number(total_pages)
            super().showPage()
        super().save()

    def _draw_page_number(self, total_pages: int) -> None:
        self.setFont("Helvetica", 8)
        self.setFillColor(_SLATE)
        self.drawRightString(
            PAGE_WIDTH - _MARGIN, 0.55 * inch, f"Page {self._pageNumber} of {total_pages}"
        )


# ---------- Styles (REPORT_DESIGN_SPEC.md §5) ----------


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "CoverBrand": ParagraphStyle(
            "CoverBrand",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=30,
            leading=34,
            textColor=_INK,
            alignment=TA_CENTER,
            spaceAfter=0,
        ),
        "CoverTitle": ParagraphStyle(
            "CoverTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=28,
            leading=32,
            textColor=_INK,
            alignment=TA_CENTER,
            spaceAfter=14,
        ),
        "CoverSub": ParagraphStyle(
            "CoverSub",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=13,
            textColor=_ACCENT,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "CoverMeta": ParagraphStyle(
            "CoverMeta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            textColor=_SLATE,
            alignment=TA_CENTER,
        ),
        "H1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=20,
            textColor=_INK,
            spaceAfter=14,
        ),
        "H2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=14,
            textColor=_INK,
            spaceBefore=10,
            spaceAfter=8,
        ),
        "H3": ParagraphStyle(
            "H3",
            parent=base["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=11,
            textColor=_ACCENT,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "Body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10.5,
            leading=16,
            textColor=_INK,
            spaceAfter=10,
        ),
        "Caption": ParagraphStyle(
            "Caption",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8.5,
            textColor=_SLATE,
            spaceAfter=6,
        ),
        "Small": ParagraphStyle(
            "Small",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=_SLATE,
        ),
    }


# ---------- Section builders (REPORT_TEMPLATE.md §5) ----------


def _build_cover(styles: dict[str, ParagraphStyle], context: dict[str, str]) -> list[Any]:
    # No display-name field exists on this platform's guest-compatible
    # `users` model (DATABASE.md §5.1) — falls back to a neutral value
    # rather than an empty field (REPORT_TEMPLATE.md §4's metadata rule).
    #
    # Logo + "MyFace" wordmark are the single largest brand element on the
    # page (REPORT_DESIGN_SPEC.md §3.2/§7.1) — Report ID is deliberately
    # not shown anywhere in the rendered report; it's retained only as
    # invisible PDF document metadata (see `_render`'s `subject=`).
    logo = _logo_drawing(_COVER_LOGO_SIZE)
    logo.hAlign = "CENTER"
    return [
        Spacer(1, 0.9 * inch),
        logo,
        Spacer(1, 0.05 * inch),
        Paragraph(_BRAND_NAME, styles["CoverBrand"]),
        Spacer(1, 0.5 * inch),
        Paragraph("Facial Analysis Report", styles["CoverTitle"]),
        Paragraph("Your Report", styles["CoverSub"]),
        Spacer(1, 0.4 * inch),
        Paragraph(f"Generated {context['generated_at']}", styles["CoverMeta"]),
    ]


def _build_disclaimer(styles: dict[str, ParagraphStyle]) -> list[Any]:
    return [
        Paragraph("About This Report", styles["H1"]),
        Paragraph(_DISCLAIMER_TEXT, styles["Body"]),
        Spacer(1, 0.2 * inch),
        Paragraph(_CONFIDENTIALITY_NOTE, styles["Caption"]),
    ]


def _build_introduction(styles: dict[str, ParagraphStyle]) -> list[Any]:
    intro = (
        "This report is built from your uploaded photo and your answers to our "
        "onboarding questionnaire. Each of the following sections covers one facial "
        "feature area, always in the same structure: a short written analysis, what's "
        "already working well, and, where relevant, a suggestion worth considering."
    )
    vocabulary = (
        "Where a recommendation is included, it is described in plain language rather "
        "than a numeric score, since this is an AI-generated assessment, not a "
        "diagnostic measurement."
    )
    return [
        Paragraph("Understanding Your Report", styles["H1"]),
        Paragraph(intro, styles["Body"]),
        Paragraph(vocabulary, styles["Body"]),
    ]


def _build_overview(styles: dict[str, ParagraphStyle], content: Mapping[str, Any]) -> list[Any]:
    rows: list[list[Any]] = [
        [Paragraph("Feature Area", styles["H3"]), Paragraph("At a Glance", styles["H3"])]
    ]
    for key in _FEATURE_DISPLAY_ORDER:
        feature = content.get(key)
        summary_value = feature.get("summary") if isinstance(feature, Mapping) else None
        summary = str(summary_value) if summary_value not in (None, "") else None
        excerpt = _excerpt(summary) if summary else "Not yet available."
        rows.append(
            [
                Paragraph(_FEATURE_DISPLAY_NAMES[key], styles["Body"]),
                Paragraph(excerpt, styles["Small"]),
            ]
        )

    table = Table(rows, colWidths=[1.3 * inch, 4.5 * inch])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.75, _MIST),
                ("LINEBELOW", (0, 1), (-1, -1), 0.5, _MIST),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return [
        Paragraph("Overview", styles["H1"]),
        Paragraph(
            "A quick index of every feature area covered in this report, in the order "
            "they appear below.",
            styles["Body"],
        ),
        Spacer(1, 0.15 * inch),
        table,
    ]


def _build_crop_image(
    styles: dict[str, ParagraphStyle], key: str, crop_bytes: bytes | None
) -> list[Any]:
    """The feature-area photo crop + caption (REPORT_DESIGN_SPEC.md §7.6/§10),
    or `[]` if none was provided/it couldn't be decoded — an absent image is
    a normal degradation, not an error (`image_crops.py`'s own contract).
    """
    if not crop_bytes:
        return []
    try:
        buffer = io.BytesIO(crop_bytes)
        reader = ImageReader(buffer)
        px_width, px_height = reader.getSize()
        if px_width <= 0 or px_height <= 0:
            return []
        scale = min(_MAX_IMAGE_WIDTH / px_width, _MAX_IMAGE_HEIGHT / px_height, 1.0)
        buffer.seek(0)
        image = RLImage(buffer, width=px_width * scale, height=px_height * scale)
    except Exception:  # noqa: BLE001 - a bad crop must never break the whole report
        return []
    caption = Paragraph(
        f"Detail from your uploaded photo — {_FEATURE_DISPLAY_NAMES[key].lower()} region.",
        styles["Caption"],
    )
    return [image, caption, Spacer(1, 0.1 * inch)]


def _build_feature_section(
    styles: dict[str, ParagraphStyle], key: str, feature_content: Any, crop_bytes: bytes | None
) -> list[Any]:
    name = _FEATURE_DISPLAY_NAMES[key]
    story: list[Any] = [Paragraph(name, styles["H1"])]
    story += _build_crop_image(styles, key, crop_bytes)

    if not isinstance(feature_content, Mapping):
        story.append(
            Paragraph(
                "A full analysis for this feature area is not yet available.", styles["Body"]
            )
        )
        return story

    score = feature_content.get("score")
    if score is not None:
        story.append(Paragraph(f"Overall Score: {score}", styles["H3"]))

    measurement = feature_content.get("measurement")
    if measurement:
        story.append(Paragraph(f"Measurement: {measurement}", styles["Caption"]))

    # `observations` is the fuller field REPORT_TEMPLATE.md §6 describes;
    # today's AI stage only ever produces `summary` (module docstring) —
    # falling back to it keeps this section non-empty either way.
    observations = feature_content.get("observations") or feature_content.get("summary")
    if observations:
        story.append(Paragraph("Observations", styles["H2"]))
        story.append(Paragraph(str(observations), styles["Body"]))

    strengths = feature_content.get("strengths")
    if strengths:
        story.append(Paragraph("Strengths", styles["H2"]))
        for item in _as_list(strengths):
            story.append(Paragraph(str(item), styles["Body"]))

    weaknesses = feature_content.get("weaknesses")
    if weaknesses:
        story.append(Paragraph("Areas of Note", styles["H2"]))
        for item in _as_list(weaknesses):
            story.append(Paragraph(str(item), styles["Body"]))

    recommendations = feature_content.get("recommendations")
    if recommendations:
        story.append(Paragraph("Recommendations", styles["H2"]))
        for item in _as_list(recommendations):
            story.append(Paragraph(f"• {item}", styles["Body"]))

    confidence = feature_content.get("confidence")
    if confidence:
        story.append(Paragraph(f"Confidence: {confidence}", styles["Caption"]))

    summary_line = feature_content.get("summary_line")
    if summary_line:
        story.append(Paragraph(f"In short: {summary_line}", styles["Caption"]))

    return story


def _build_recommendations(
    styles: dict[str, ParagraphStyle], content: Mapping[str, Any]
) -> list[Any]:
    """Overall Recommendations + Next Steps (`REPORT_TEMPLATE.md` §5.16-5.17)."""
    all_recommendations: list[tuple[str, str]] = []
    for key in _FEATURE_DISPLAY_ORDER:
        feature = content.get(key)
        if not isinstance(feature, Mapping):
            continue
        for item in _as_list(feature.get("recommendations")):
            all_recommendations.append((_FEATURE_DISPLAY_NAMES[key], item))

    story: list[Any] = [Paragraph("Recommendations", styles["H1"])]
    if not all_recommendations:
        # §5.16 Display Conditions: still renders even with zero
        # Priority/Recommended items — never an empty section.
        story.append(
            Paragraph(
                "No specific recommendations were flagged in this analysis. Continue with "
                "your current routine, and consider a follow-up analysis in the future if "
                "your goals or concerns change.",
                styles["Body"],
            )
        )
        return story

    for area, item in all_recommendations:
        story.append(Paragraph(f"<b>{area}:</b> {item}", styles["Body"]))

    story.append(Paragraph("Next Steps", styles["H2"]))
    for index, (area, item) in enumerate(all_recommendations, start=1):
        story.append(Paragraph(f"{index}. ({area}) {item}", styles["Body"]))
    return story


def _build_appendix(styles: dict[str, ParagraphStyle], context: dict[str, str]) -> list[Any]:
    glossary_rows = [
        [Paragraph("Term", styles["H3"]), Paragraph("Meaning", styles["H3"])],
        [
            Paragraph("Score", styles["Small"]),
            Paragraph("A graded standing for a feature area, where provided.", styles["Small"]),
        ],
        [
            Paragraph("Confidence", styles["Small"]),
            Paragraph("How certain the analysis is in a specific finding.", styles["Small"]),
        ],
        [
            Paragraph("Recommendation", styles["Small"]),
            Paragraph("A suggestion worth considering, not a prescription.", styles["Small"]),
        ],
    ]
    table = Table(glossary_rows, colWidths=[1.5 * inch, 4.3 * inch])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.75, _MIST),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    methodology = (
        "This report was produced by an automated pipeline: computer-vision landmark "
        "measurements from your uploaded photo were combined with your questionnaire "
        "answers and passed to an AI model, which generated the written analysis above. "
        "No part of this report was reviewed by a human before delivery."
    )
    return [
        Paragraph("Appendix", styles["H1"]),
        Paragraph("Glossary", styles["H2"]),
        table,
        Spacer(1, 0.2 * inch),
        Paragraph("Methodology", styles["H2"]),
        Paragraph(methodology, styles["Body"]),
        Spacer(1, 0.2 * inch),
        Paragraph(
            f"Report Template Version {TEMPLATE_VERSION} · Schema Version {context['version']}",
            styles["Small"],
        ),
    ]


# ---------- Small helpers ----------


def _as_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list | tuple):
        return [str(item) for item in value]
    return [str(value)]


def _excerpt(text: str, max_chars: int = 160) -> str:
    text = text.strip()
    period_index = text.find(". ")
    if 0 < period_index < max_chars:
        return text[: period_index + 1]
    return text if len(text) <= max_chars else text[: max_chars - 1].rstrip() + "…"
