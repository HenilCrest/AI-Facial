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
import math
import pathlib
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from reportlab.graphics.shapes import Circle, Drawing, Ellipse, Line, Path, Polygon, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as reportlab_canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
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
# Version change," and the new Image field in §6 is exactly that. Still
# tracked on `report_files.template_version` for provenance
# (`report/service.py`) even though it's no longer rendered on the page
# itself.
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

# ---------- Phase 2 additions (P2-PDF-001..008, PHASE2_TASKS.md §19) ----------
# Extends, never replaces, the Phase 1 template above — every new block
# below only renders when its corresponding data argument is provided
# (`None`/empty degrades silently), so a legacy Phase 1 report renders
# byte-for-byte as it always has (P2-PDF-008 legacy-compatibility rule).

# Seven confirmed Phase 2 pose slots, same order/labels as
# `frontend/src/config/poses.ts::POSE_GUIDANCE` — kept in sync manually
# since the CV/capture backend has no equivalent shared constant module.
_POSE_ORDER = [
    "FRONT_FACE",
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
]
_POSE_LABELS = {
    "FRONT_FACE": "Front Face",
    "LEFT_PROFILE": "Left Profile",
    "RIGHT_PROFILE": "Right Profile",
    "LEFT_45": "Left 45°",
    "RIGHT_45": "Right 45°",
    "SMILE": "Smile",
    "TOP_OF_HEAD": "Top of Head",
}

# Same three-state copy as `frontend/src/components/report/FeatureScoreSlot.tsx`
# — kept identical so a score/status never reads differently between the
# web report and the PDF (P2-PDF-001's "identical to the web report" rule).
_NOT_SCORABLE_LABEL = "Numeric scoring not applicable"
_INSUFFICIENT_EVIDENCE_LABEL = "Score unavailable — insufficient evidence"

# Same evidence-category labels as `EvidenceBadge.tsx` /
# `PHASE2_REPORT_DESIGN_SPEC.md` §11.1 — the three categories (original,
# derived, AI-generated) must never be visually interchangeable.
_ORIGINAL_PHOTO_LABEL = "Original Photo"
_ANALYSIS_CROP_LABEL = "Analysis Crop"
_ANALYSIS_ANNOTATION_LABEL = "Analysis Annotation"
_AI_GENERATED_LABEL = "AI-Generated Simulation"

# 2026-08-11 client direction (design spec:
# `docs/superpowers/specs/2026-08-11-report-radar-chart-restyle-design.md`):
# the annotation overlay (`cv/derived_evidence.py`'s circle-and-line marker)
# had no explanation anywhere in the report of what it meant. Same wording
# on web (`DerivedEvidence.tsx`) and PDF so the two never drift.
_ANNOTATION_LEGEND_TEXT = (
    "The circle marks a measurement point; the line marks the measurement span between two points."
)

_RECOMMENDATION_TIER_LABELS = [
    ("priority", "Priority"),
    ("recommended", "Recommended"),
    ("consider", "Consider"),
]

# Radar chart geometry (`PHASE2_REPORT_DESIGN_SPEC.md` §7) — mirrors
# `frontend/src/components/report/RadarChart.tsx`'s SIZE/CENTER/MAX_RADIUS
# proportions, in points instead of pixels. Kept at the original footprint
# deliberately: the chart is `KeepTogether`'d with its accessible score
# table on the Overview page (§7.5's "kept together with its legend"
# unbreakable-unit rule), and this whole block has to fit in whatever
# space is left under the "Overall Score"/"Confidence" lines above it on
# a single Letter page — enlarging the chart to give eleven two-line
# labels more room (an earlier version of this fix) pushed the combined
# block just past what fits, forcing the *entire* chart+table onto the
# next page and leaving the Overview page mostly blank. The label-overlap
# fix below (fixed-gap line stacking + quadrant anchoring) verified with
# zero collisions at this original size, so enlarging was never actually
# necessary to fix the overlap.
_RADAR_SIZE = 3.4 * inch
_RADAR_CENTER = _RADAR_SIZE / 2
_RADAR_MAX_RADIUS = _RADAR_CENTER - 0.62 * inch
_RADAR_LABEL_GAP = 22  # ring offset, past the outermost axis line, where labels anchor
_RADAR_LINE_GAP = 5  # fixed page-space half-gap between the two stacked label lines
_MAX_THUMB_WIDTH = 1.7 * inch
_MAX_THUMB_HEIGHT = 1.7 * inch

# Additional Evidence / AI-Generated Visualization: photo cards side by
# side, each with a badge label ("CROP"/"ANNOTATION"/"BEFORE"/"AFTER")
# overlaid at its top-left corner — the presentation style from a
# competitor report sample the client shared as a reference, reusing only
# this report's own existing color roles (ink badge, mist card
# border/background — §212, no new color introduced). Card width leaves
# room for a small gutter between two side by side within the ~6.7in
# content column. Deliberately a much larger, separate size from
# `_MAX_THUMB_WIDTH`/`_MAX_THUMB_HEIGHT` above, which stays a small grid
# thumbnail for the seven-photo pose gallery — a different layout this
# sizing must not affect.
_BEFORE_AFTER_CARD_WIDTH = 3.15 * inch
_BEFORE_AFTER_CARD_HEIGHT = 3.4 * inch

# Color roles (REPORT_DESIGN_SPEC.md §4).
_INK_HEX = "#2B2A28"
_ACCENT_HEX = "#9C6B30"
_SLATE_HEX = "#6B6862"
_INK = colors.HexColor(_INK_HEX)
_ACCENT = colors.HexColor(_ACCENT_HEX)
_BACKGROUND = colors.HexColor("#FBF8F3")
_SLATE = colors.HexColor(_SLATE_HEX)
_MIST = colors.HexColor("#E4DFD6")
# A light tint of the existing accent role (not a new color introduced,
# REPORT_DESIGN_SPEC.md §212/§7.3) used to highlight which score-table rows
# actually carry a numeric score — same ~8% accent-over-background mix
# `ReportHero.tsx`'s header gradient already uses on the web report.
_ACCENT_TINT = colors.HexColor("#F3EDE3")

# Typography (REPORT_DESIGN_SPEC.md §5): the same two-family pairing the web
# report already uses (`frontend/src/app/layout.tsx`) — Manrope for
# headings/body, IBM Plex Mono reserved for "numbers on charts, axis labels"
# (§5's "Charts / data labels" row) — instead of reportlab's generic
# Helvetica core font, which the web report never uses anywhere.
_FONT_DIR = pathlib.Path(__file__).resolve().parent / "assets" / "fonts"
_FONT_BODY = "Manrope"
_FONT_BODY_BOLD = "Manrope-Bold"
_FONT_MONO = "PlexMono"
_FONT_MONO_MEDIUM = "PlexMono-Medium"
_FONTS_REGISTERED = False


def _register_fonts() -> None:
    """Registers the embedded TTFs with reportlab exactly once per process.

    Manrope ships upstream (`google/fonts` OFL) as a single variable font
    with no italic master, instantiated here at build time into static
    Regular/Bold weights (`Manrope-Regular.ttf`/`Manrope-Bold.ttf`) — there
    is no `Manrope-Italic` to register. `<i>`/oblique requests fall back to
    the regular weight rather than a skewed or missing glyph; this doesn't
    fight `REPORT_DESIGN_SPEC.md` §5, which already prefers color/size
    treatment over italics for whole captions/disclaimers anyway. IBM Plex
    Mono is registered at the same two weights (400/500) the web report
    loads (`layout.tsx`'s `IBM_Plex_Mono({ weight: ["400", "500"] })`) —
    no heavier weight is introduced that the project doesn't already use.
    """
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    pdfmetrics.registerFont(TTFont(_FONT_BODY, str(_FONT_DIR / "Manrope-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(_FONT_BODY_BOLD, str(_FONT_DIR / "Manrope-Bold.ttf")))
    pdfmetrics.registerFont(TTFont(_FONT_MONO, str(_FONT_DIR / "IBMPlexMono-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(_FONT_MONO_MEDIUM, str(_FONT_DIR / "IBMPlexMono-Medium.ttf")))
    pdfmetrics.registerFontFamily(
        _FONT_BODY,
        normal=_FONT_BODY,
        bold=_FONT_BODY_BOLD,
        italic=_FONT_BODY,
        boldItalic=_FONT_BODY_BOLD,
    )
    _FONTS_REGISTERED = True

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
    scoring: Mapping[str, Any] | None = None,
    scoring_version: str | None = None,
    pose_images: Mapping[str, bytes] | None = None,
    derived_evidence: Mapping[str, list[Mapping[str, Any]]] | None = None,
    before_after: Mapping[str, Mapping[str, Any]] | None = None,
) -> bytes:
    """Render `analysis_content` into a complete report PDF and return its bytes.

    Args:
        report_id: The owning `facial_analyses.id`. Shown on the Cover
            page only — the running header identifies the product
            (`_BRAND_NAME`), not the report instance.
        generated_at: Timestamp shown on the cover/footer.
        schema_version: `facial_analyses.schema_version` (kept for PDF
            metadata / future appendix use — not printed in the running
            footer; client-directed 2026-08-04: footer shows the
            generated date only).
        analysis_content: The persisted, schema-validated analysis
            content. Anything other than a real mapping (e.g. `None`) is
            treated as empty rather than raising — the malformed-input
            failure path is a gracefully degraded document, not a crash.
        feature_crops: Optional per-feature-area photo crop, keyed like
            `analysis_content` (`report/image_crops.py`). A feature
            section with no matching key simply renders without an
            image — this is expected, not an error, whenever landmark
            detection couldn't run against the original photo.
        scoring: Phase 2 only (P2-PDF-001) — `{"overall_score",
            "overall_confidence", "feature_scores"}`, the same shape
            `GET /reports/{id}`'s `scoring` object exposes
            (`app.modules.analysis.feature_scores.to_public_view`).
            `None` for a legacy Phase 1 analysis — omits the score/chart
            block and the pose gallery entirely (§18.1 legacy-unchanged
            rule), never a placeholder.
        scoring_version: Optional, shown only as minimal, non-prominent
            metadata in the Appendix (P2-PDF-008) — never in the running
            header/footer.
        pose_images: Phase 2 only (P2-PDF-002) — `{pose_type: raw image
            bytes}` for the caller's own validated pose captures. Missing
            entries are simply omitted from the gallery grid.
        derived_evidence: Phase 2 only (P2-PDF-004) — `{feature: [{"bytes",
            "asset_type", "source_pose"}, ...]}`. Always additive; a
            feature absent here renders with no "Additional evidence"
            block, never a placeholder (P2-PDF-007).
        before_after: Phase 2 only (P2-PDF-005) — `{feature: {"before_bytes",
            "after_bytes", "label"}}`, already resolved by the caller to
            only the features/analyses eligible to show it (unlocked,
            `generated` status) — this function does not itself re-check
            payment state; the caller (`ReportService.render_and_store`)
            owns that gate.

    Raises:
        ReportGenerationError: Rendering failed for any reason.
    """
    content = analysis_content if isinstance(analysis_content, Mapping) else {}
    crops = feature_crops if isinstance(feature_crops, Mapping) else {}
    scoring_data = scoring if isinstance(scoring, Mapping) else None
    poses = pose_images if isinstance(pose_images, Mapping) else {}
    derived = derived_evidence if isinstance(derived_evidence, Mapping) else {}
    before_after_data = before_after if isinstance(before_after, Mapping) else {}
    context = {
        "report_id": str(report_id)[:8],
        "generated_at": generated_at.strftime("%B %d, %Y"),
        "version": schema_version or "",
        "scoring_version": scoring_version or "",
    }

    try:
        return _render(
            content, context, crops, scoring_data, poses, derived, before_after_data
        )
    except ReportGenerationError:
        raise
    except Exception as exc:  # noqa: BLE001 - intentional catch-all boundary
        raise ReportGenerationError(f"PDF rendering failed: {exc}") from exc


def _render(
    content: Mapping[str, Any],
    context: dict[str, str],
    crops: Mapping[str, bytes],
    scoring: Mapping[str, Any] | None,
    pose_images: Mapping[str, bytes],
    derived_evidence: Mapping[str, list[Mapping[str, Any]]],
    before_after: Mapping[str, Mapping[str, Any]],
) -> bytes:
    buffer = io.BytesIO()
    _register_fonts()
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
    story += _build_overview(styles, content, scoring)
    story.append(PageBreak())

    # P2-PDF-002: seven-pose evidence overview — Phase 2 only (no pose
    # images means either a legacy analysis or a Phase 2 one still missing
    # its captures, both of which simply skip this page, §8/§22).
    if pose_images:
        story += _build_pose_gallery(styles, pose_images)
        story.append(PageBreak())

    feature_scores = (scoring or {}).get("feature_scores") if scoring else None
    if not isinstance(feature_scores, Mapping):
        feature_scores = None
    for key in _FEATURE_DISPLAY_ORDER:
        story += _build_feature_section(
            styles,
            key,
            content.get(key),
            crops.get(key),
            score_entry=(feature_scores or {}).get(key) if feature_scores else None,
            derived_assets=derived_evidence.get(key),
            before_after_entry=before_after.get(key),
        )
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
    canvas_obj.setFont(_FONT_BODY_BOLD, 10)
    canvas_obj.setFillColor(_INK)
    canvas_obj.drawString(_MARGIN + logo_size + 6, header_y, _BRAND_NAME)

    canvas_obj.setFont(_FONT_BODY, 8)
    canvas_obj.setFillColor(_SLATE)
    canvas_obj.drawRightString(PAGE_WIDTH - _MARGIN, header_y, _REPORT_TITLE_SHORT)
    canvas_obj.setStrokeColor(_MIST)
    canvas_obj.line(_MARGIN, header_y - 0.18 * inch, PAGE_WIDTH - _MARGIN, header_y - 0.18 * inch)

    footer_y = 0.5 * inch
    canvas_obj.setFont(_FONT_BODY, 8)
    canvas_obj.setFillColor(_SLATE)
    canvas_obj.drawString(_MARGIN, footer_y, f"Generated {context['generated_at']}")
    canvas_obj.drawCentredString(PAGE_WIDTH / 2, footer_y, _CONFIDENTIALITY_NOTE)
    canvas_obj.restoreState()


def _draw_logo_mark(canvas_obj: Any, x: float, y: float, size: float) -> None:
    """Port of `frontend/src/components/layout/Logo.tsx`: viewfinder corner
    brackets (bloom) around a smiling face silhouette (ink) — same mark used
    in the website header. Redrawn with reportlab primitives so the PDF
    needs no SVG dependency.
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

    # Smile matching Logo.tsx: `M13 20.5c1.4 1 4.6 1 6 0` (controls at y=21.5).
    canvas_obj.setLineWidth(max(0.4, 0.9 * scale))
    path = canvas_obj.beginPath()
    path.moveTo(px(13), py(20.5))
    path.curveTo(px(14.4), py(21.5), px(17.6), py(21.5), px(19), py(20.5))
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
        drawing.add(Line(cx, cy, cx + dx * arm, cy, strokeColor=_ACCENT, strokeWidth=stroke_w))
        drawing.add(Line(cx, cy, cx, cy + dy * arm, strokeColor=_ACCENT, strokeWidth=stroke_w))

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
    # Smile matching Logo.tsx: `M13 20.5c1.4 1 4.6 1 6 0` (controls at y=21.5).
    smile.moveTo(sx(13), sy(20.5))
    smile.curveTo(sx(14.4), sy(21.5), sx(17.6), sy(21.5), sx(19), sy(20.5))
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
        self.setFont(_FONT_BODY, 8)
        self.setFillColor(_SLATE)
        self.drawRightString(
            PAGE_WIDTH - _MARGIN, 0.5 * inch, f"Page {self._pageNumber} of {total_pages}"
        )


# ---------- Styles (REPORT_DESIGN_SPEC.md §5) ----------


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "CoverBrand": ParagraphStyle(
            "CoverBrand",
            parent=base["Normal"],
            fontName=_FONT_BODY_BOLD,
            fontSize=30,
            leading=34,
            textColor=_INK,
            alignment=TA_CENTER,
            spaceAfter=0,
        ),
        "CoverTitle": ParagraphStyle(
            "CoverTitle",
            parent=base["Title"],
            fontName=_FONT_BODY_BOLD,
            fontSize=28,
            leading=32,
            textColor=_INK,
            alignment=TA_CENTER,
            spaceAfter=14,
        ),
        "CoverSub": ParagraphStyle(
            "CoverSub",
            parent=base["Normal"],
            fontName=_FONT_BODY,
            fontSize=13,
            textColor=_ACCENT,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "CoverMeta": ParagraphStyle(
            "CoverMeta",
            parent=base["Normal"],
            fontName=_FONT_BODY,
            fontSize=10,
            textColor=_SLATE,
            alignment=TA_CENTER,
        ),
        "H1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName=_FONT_BODY_BOLD,
            fontSize=20,
            textColor=_INK,
            spaceAfter=14,
        ),
        "H2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName=_FONT_BODY_BOLD,
            fontSize=14,
            textColor=_INK,
            spaceBefore=10,
            spaceAfter=8,
        ),
        "H3": ParagraphStyle(
            "H3",
            parent=base["Heading3"],
            fontName=_FONT_BODY_BOLD,
            fontSize=11,
            textColor=_ACCENT,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "Body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName=_FONT_BODY,
            fontSize=10.5,
            leading=16,
            textColor=_INK,
            spaceAfter=10,
        ),
        "Caption": ParagraphStyle(
            "Caption",
            parent=base["Normal"],
            # No italic master exists for Manrope (see `_register_fonts`) —
            # regular weight, still visually distinguished by size/color per
            # this style's own smaller size + secondary-gray color.
            fontName=_FONT_BODY,
            fontSize=8.5,
            textColor=_SLATE,
            spaceAfter=6,
        ),
        # Same role as "Caption" (a photo's own label), bolded so each large
        # Additional Evidence / AI-Generated Visualization photo's caption
        # reads as a distinct heading for that photo rather than blending
        # into surrounding body text — ink, not the secondary caption gray,
        # so the weight change actually reads at this size.
        "CaptionBold": ParagraphStyle(
            "CaptionBold",
            parent=base["Normal"],
            fontName=_FONT_BODY_BOLD,
            fontSize=9.5,
            textColor=_INK,
            spaceAfter=6,
        ),
        "Small": ParagraphStyle(
            "Small",
            parent=base["Normal"],
            fontName=_FONT_BODY,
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


def _build_overview(
    styles: dict[str, ParagraphStyle], content: Mapping[str, Any], scoring: Mapping[str, Any] | None
) -> list[Any]:
    story: list[Any] = []
    story.append(Paragraph("Overview", styles["H1"]))
    if scoring:
        story += _build_score_and_chart(styles, scoring)
    story += _build_feature_index_table(styles, content)
    return story


def _build_score_and_chart(styles: dict[str, ParagraphStyle], scoring: Mapping[str, Any]) -> list[Any]:
    """P2-PDF-001: overall score + confidence + radar chart, sourced only
    from `scoring` (the same object `GET /reports/{id}` returns) — never
    recomputed here (`PHASE2_REPORT_DESIGN_SPEC.md` §7.1/§7.6).
    """
    block: list[Any] = []
    overall_score = scoring.get("overall_score")
    overall_confidence = scoring.get("overall_confidence")
    # Score and confidence are always two separate lines/elements — never
    # merged into one number (§6.2 "Score ≠ confidence, always").
    if overall_score is not None:
        block.append(Paragraph(f"Overall Score: {overall_score}", styles["H2"]))
        if overall_confidence:
            block.append(Paragraph(f"Confidence: {overall_confidence}", styles["Caption"]))
        block.append(Spacer(1, 0.1 * inch))

    feature_scores = scoring.get("feature_scores")
    if isinstance(feature_scores, Mapping) and feature_scores:
        chart = _build_radar_chart(feature_scores)
        if chart is not None:
            chart.hAlign = "CENTER"
            legend = Paragraph(
                "Only features with a validated numeric score appear on this chart. "
                "Every feature — scored or not — is covered in its own section below.",
                styles["Caption"],
            )
            block.append(
                KeepTogether(
                    [chart, Spacer(1, 0.1 * inch), _build_score_table(styles, feature_scores), legend]
                )
            )
            block.append(Spacer(1, 0.2 * inch))
    return block


def _score_status_text(entry: Mapping[str, Any] | None) -> str:
    """Same three-state copy as `FeatureScoreSlot.tsx` (P2-PDF-001/003)."""
    if not isinstance(entry, Mapping):
        return "Not available"
    if entry.get("scoring_status") == "scorable_with_score" and entry.get("score") is not None:
        confidence = entry.get("confidence")
        return f"{entry['score']} (Confidence: {confidence})" if confidence else str(entry["score"])
    if entry.get("scoring_status") == "insufficient_evidence":
        return _INSUFFICIENT_EVIDENCE_LABEL
    return _NOT_SCORABLE_LABEL


def _radar_label_anchor(x: float) -> tuple[str, float]:
    """Anchor a radar-chart axis label away from the chart center instead
    of always centering it, so a label's text grows outward and is less
    likely to run into a neighboring axis's label."""
    dx = x - _RADAR_CENTER
    if dx > 6:
        return "start", x + 2
    if dx < -6:
        return "end", x - 2
    return "middle", x


def _radar_axis_value_text(entry: Mapping[str, Any]) -> str:
    """Compact on-chart value text for a scorable entry. The full
    `_score_status_text` wording is always available in the accessible
    score table printed alongside the chart (§7.5) — a shorter form here
    reduces each axis's label width, which (together with the fixed-gap
    stacking below) keeps closely-spaced axes from colliding."""
    score = entry.get("score")
    confidence = entry.get("confidence")
    return f"{score} ({confidence})" if confidence else str(score)


def _is_scorable(entry: Mapping[str, Any] | None) -> bool:
    return (
        isinstance(entry, Mapping)
        and entry.get("scoring_status") == "scorable_with_score"
        and entry.get("score") is not None
    )


def _build_radar_chart(feature_scores: Mapping[str, Any]) -> Drawing | None:
    """A static vector rendering of `feature_scores` — a pure presentation
    layer, never a second scoring engine (§7.1/§7.6). A feature that isn't
    `scoring_status: "scorable_with_score"` for this analysis is omitted
    from the chart entirely rather than plotted at a placeholder radius —
    per an explicit client direction dated 2026-08-11
    (`docs/superpowers/specs/2026-08-11-report-radar-chart-restyle-design.md`,
    amending `PHASE2_REPORT_DESIGN_SPEC.md` §7.4/§10 for this chart only).
    Every remaining axis's value is printed as a permanent adjacent label
    since a PDF has no hover affordance (§7.5).
    """
    try:
        keys = [
            key
            for key in _FEATURE_DISPLAY_ORDER
            if key in feature_scores and _is_scorable(feature_scores.get(key))
        ]
        if not keys:
            return None
        total = len(keys)
        drawing = Drawing(_RADAR_SIZE, _RADAR_SIZE)

        def point_at(index: int, radius: float) -> tuple[float, float]:
            angle = (math.pi * 2 * index) / total - math.pi / 2
            return (
                _RADAR_CENTER + radius * math.cos(angle),
                _RADAR_CENTER + radius * math.sin(angle),
            )

        polygon_points: list[float] = []
        for index, key in enumerate(keys):
            entry = feature_scores[key]
            outer_x, outer_y = point_at(index, _RADAR_MAX_RADIUS)
            drawing.add(Line(_RADAR_CENTER, _RADAR_CENTER, outer_x, outer_y, strokeColor=_MIST, strokeWidth=0.75))
            radius = (float(entry["score"]) / 100.0) * _RADAR_MAX_RADIUS
            x, y = point_at(index, radius)
            polygon_points += [x, y]

        if total > 1:
            drawing.add(
                Polygon(
                    polygon_points,
                    strokeColor=_INK,
                    strokeWidth=1.5,
                    fillColor=_INK,
                    fillOpacity=0.16,
                )
            )

        for index, key in enumerate(keys):
            entry = feature_scores[key]
            radius = (float(entry["score"]) / 100.0) * _RADAR_MAX_RADIUS
            px, py = point_at(index, radius)
            drawing.add(Circle(px, py, 3, strokeColor=None, fillColor=_INK))
            # The two label lines are stacked by a FIXED page-space vertical
            # gap, not by a further radius offset along the same ray —
            # radius-based stacking degenerates to near-zero vertical
            # separation for a near-horizontal axis (its two label points
            # then differ almost only in x, with both centered on the same
            # x too), which is what produced collided/overlapping chart
            # labels for the densely-packed eleven-axis chart. This is a
            # root-cause fix to the layout, not a font/size tweak.
            anchor_x, anchor_y = point_at(index, _RADAR_MAX_RADIUS + _RADAR_LABEL_GAP)
            text_anchor, label_x = _radar_label_anchor(anchor_x)
            drawing.add(
                String(
                    label_x,
                    anchor_y + _RADAR_LINE_GAP,
                    _FEATURE_DISPLAY_NAMES.get(key, key),
                    fontName=_FONT_BODY,
                    fontSize=7,
                    fillColor=_SLATE,
                    textAnchor=text_anchor,
                )
            )
            # Reuses the report's existing ink text role (§212, no
            # chart-only color introduced) — every axis shown is scorable
            # now, so there's no separate muted/unavailable treatment left
            # to distinguish.
            drawing.add(
                String(
                    label_x,
                    anchor_y - _RADAR_LINE_GAP - 6,
                    _radar_axis_value_text(entry),
                    fontName=_FONT_MONO_MEDIUM,
                    fontSize=6,
                    fillColor=_INK,
                    textAnchor=text_anchor,
                )
            )
        return drawing
    except Exception:  # noqa: BLE001 - a chart failure must never break the whole report
        return None


def _score_table_value_markup(entry: Mapping[str, Any] | None) -> str:
    """Same wording as `_score_status_text` (kept identical so the table
    text a test/reader sees never differs from the chart's fallback), with
    inline rich-text highlighting layered on top: bold accent color for an
    actual score, muted italic slate for an unavailable one — paired with
    the text itself, never color alone (§15/§599), reusing only the
    existing accent/slate roles (§212)."""
    text = _score_status_text(entry)
    if isinstance(entry, Mapping) and entry.get("scoring_status") == "scorable_with_score" and entry.get("score") is not None:
        return f'<b><font color="{_ACCENT_HEX}">{text}</font></b>'
    return f'<i><font color="{_SLATE_HEX}">{text}</font></i>'


def _build_score_table(styles: dict[str, ParagraphStyle], feature_scores: Mapping[str, Any]) -> Table:
    """The chart's accessible text-equivalent (§7.5) — same scorable-only
    set the chart itself now plots (2026-08-11 client direction, see
    `_build_radar_chart`'s docstring), each row highlighted with a light
    accent-tint background (`_ACCENT_TINT`) since every row here carries an
    actual numeric score.
    """
    rows: list[list[Any]] = [
        [Paragraph("Feature", styles["H3"]), Paragraph("Score", styles["H3"])]
    ]
    style_commands: list[tuple[Any, ...]] = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, _MIST),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    row_index = 1
    for key in _FEATURE_DISPLAY_ORDER:
        entry = feature_scores.get(key)
        if not _is_scorable(entry):
            continue
        style_commands.append(("BACKGROUND", (0, row_index), (-1, row_index), _ACCENT_TINT))
        rows.append(
            [
                Paragraph(_FEATURE_DISPLAY_NAMES[key], styles["Small"]),
                Paragraph(_score_table_value_markup(entry), styles["Small"]),
            ]
        )
        row_index += 1
    table = Table(rows, colWidths=[1.5 * inch, 4.3 * inch])
    table.setStyle(TableStyle(style_commands))
    # reportlab's `Table` default `hAlign` is `CENTER`, which centers any
    # table narrower than the frame instead of flushing it to the same
    # left margin every heading/paragraph in this report uses — left
    # explicit here (and on every other `Table` below) so tables never
    # drift out of alignment with the rest of the page.
    table.hAlign = "LEFT"
    return table


def _build_pose_gallery(styles: dict[str, ParagraphStyle], pose_images: Mapping[str, bytes]) -> list[Any]:
    """P2-PDF-002: the seven validated pose originals, shown once — no
    crops, no annotations, no AI-generated content (§8.4). Each tile
    carries the Category A "Original Photo" indicator (§11.1). Missing
    slots are simply omitted, never a broken-image placeholder.
    """
    tiles: list[Any] = []
    for pose_type in _POSE_ORDER:
        image_bytes = pose_images.get(pose_type)
        if not image_bytes:
            continue
        image = _image_flowable(image_bytes, _MAX_THUMB_WIDTH, _MAX_THUMB_HEIGHT)
        if image is None:
            continue
        # A plain list of flowables as the cell value (not `KeepTogether`,
        # whose `wrap()` deliberately reports an oversized height to force
        # a page break — incompatible with a `Table`'s own cell-sizing
        # pass). A whole table row already moves to the next page as one
        # unit if it doesn't fit, which is enough to satisfy "never split
        # mid-row" (§8.3).
        tiles.append(
            [
                image,
                Paragraph(_POSE_LABELS.get(pose_type, pose_type), styles["Small"]),
                Paragraph(_ORIGINAL_PHOTO_LABEL, styles["Caption"]),
            ]
        )

    if not tiles:
        return []

    rows = [tiles[i : i + 3] for i in range(0, len(tiles), 3)]
    for row in rows:
        while len(row) < 3:
            row.append("")
    table = Table(rows, colWidths=[2.05 * inch] * 3)
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    table.hAlign = "LEFT"  # reportlab default is CENTER — see `_build_score_table`
    return [
        Paragraph("Your Photo Evidence", styles["H1"]),
        Paragraph(
            "The seven validated photos used as the basis for this analysis.",
            styles["Body"],
        ),
        Spacer(1, 0.15 * inch),
        table,
    ]


def _build_feature_index_table(styles: dict[str, ParagraphStyle], content: Mapping[str, Any]) -> list[Any]:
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
    table.hAlign = "LEFT"  # reportlab default is CENTER — see `_build_score_table`
    return [
        Paragraph(
            "A quick index of every feature area covered in this report, in the order "
            "they appear below.",
            styles["Body"],
        ),
        Spacer(1, 0.15 * inch),
        table,
    ]


class _LabeledPhoto(Flowable):
    """A photo in a rounded, bordered card with a small solid badge label
    overlaid at its top-left corner (e.g. "BEFORE"/"AFTER") — the
    presentation style from a competitor report sample the client shared
    as a reference for Before/After, reproduced here using only this
    report's own existing color roles (ink badge, mist card border —
    `REPORT_DESIGN_SPEC.md` §212, no new color introduced) rather than
    copying that reference's own colors. Always reports a fixed
    `width`x`height` footprint (unlike `_image_flowable`, which reports
    the image's own scaled size) so two of these side by side in a Table
    row form a matched pair of cards regardless of the two source photos'
    native resolution/aspect ratio.
    """

    def __init__(self, reader: ImageReader, width: float, height: float, badge_text: str) -> None:
        super().__init__()
        self._reader = reader
        self.width = width
        self.height = height
        self._badge_text = badge_text

    def wrap(self, _avail_width: float, _avail_height: float) -> tuple[float, float]:
        return self.width, self.height

    def draw(self) -> None:
        canv = self.canv
        radius = min(self.width, self.height) * 0.05

        # Image, clipped to the card's rounded corners. A mist-colored fill
        # sits underneath so any letterboxing from `preserveAspectRatio`
        # (the source photo's aspect ratio rarely matches the card's
        # exactly) reads as a card background, not empty space.
        canv.saveState()
        clip_path = canv.beginPath()
        clip_path.roundRect(0, 0, self.width, self.height, radius)
        canv.clipPath(clip_path, stroke=0)
        canv.setFillColor(_MIST)
        canv.rect(0, 0, self.width, self.height, stroke=0, fill=1)
        canv.drawImage(
            self._reader,
            0,
            0,
            self.width,
            self.height,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )
        canv.restoreState()

        canv.saveState()
        canv.setStrokeColor(_MIST)
        canv.setLineWidth(1)
        canv.roundRect(0.5, 0.5, self.width - 1, self.height - 1, radius, stroke=1, fill=0)
        canv.restoreState()

        canv.saveState()
        font_name, font_size = _FONT_BODY_BOLD, 8
        text_width = pdfmetrics.stringWidth(self._badge_text, font_name, font_size)
        pad_x, pad_y = 7, 4
        badge_w = text_width + pad_x * 2
        badge_h = font_size + pad_y * 2
        margin = 8
        bx, by = margin, self.height - badge_h - margin
        canv.setFillColor(_INK)
        canv.roundRect(bx, by, badge_w, badge_h, 3, stroke=0, fill=1)
        canv.setFillColor(colors.white)
        canv.setFont(font_name, font_size)
        canv.drawString(bx + pad_x, by + pad_y - 1, self._badge_text)
        canv.restoreState()


def _badge_photo_flowable(
    image_bytes: bytes | None, width: float, height: float, badge_text: str
) -> "_LabeledPhoto | None":
    """`_LabeledPhoto` counterpart to `_image_flowable` — `None` on a
    missing/undecodable image, same graceful-degradation contract.
    """
    if not image_bytes:
        return None
    try:
        buffer = io.BytesIO(image_bytes)
        reader = ImageReader(buffer)
        px_width, px_height = reader.getSize()
        if px_width <= 0 or px_height <= 0:
            return None
    except Exception:  # noqa: BLE001 - a bad image must never break the whole report
        return None
    return _LabeledPhoto(reader, width, height, badge_text)


def _image_flowable(image_bytes: bytes | None, max_width: float, max_height: float) -> RLImage | None:
    """Decode `image_bytes` into an `RLImage` scaled to fit within
    `max_width`x`max_height` (never upscaled), or `None` if `image_bytes`
    is empty/undecodable — a bad/missing image is a normal degradation
    everywhere this is used, never an error (P2-PDF-007).
    """
    if not image_bytes:
        return None
    try:
        buffer = io.BytesIO(image_bytes)
        reader = ImageReader(buffer)
        px_width, px_height = reader.getSize()
        if px_width <= 0 or px_height <= 0:
            return None
        scale = min(max_width / px_width, max_height / px_height, 1.0)
        buffer.seek(0)
        return RLImage(buffer, width=px_width * scale, height=px_height * scale)
    except Exception:  # noqa: BLE001 - a bad image must never break the whole report
        return None


def _build_crop_image(
    styles: dict[str, ParagraphStyle], key: str, crop_bytes: bytes | None
) -> list[Any]:
    """The feature-area photo crop + caption (REPORT_DESIGN_SPEC.md §7.6/§10),
    or `[]` if none was provided/it couldn't be decoded — an absent image is
    a normal degradation, not an error (`image_crops.py`'s own contract).
    """
    image = _image_flowable(crop_bytes, _MAX_IMAGE_WIDTH, _MAX_IMAGE_HEIGHT)
    if image is None:
        return []
    caption = Paragraph(
        f"Detail from your uploaded photo — {_FEATURE_DISPLAY_NAMES[key].lower()} region.",
        styles["Caption"],
    )
    return [image, caption, Spacer(1, 0.1 * inch)]


def _build_derived_evidence_block(
    styles: dict[str, ParagraphStyle], assets: list[Mapping[str, Any]] | None
) -> list[Any]:
    """P2-PDF-004: optional feature-specific crops/annotations
    (`visual_evidence.derived`) — Category B evidence (§11.1), always
    traceable to its source pose. `[]` when absent/empty is a fully valid
    state (`PHASE2_REPORT_DESIGN_SPEC.md` §12.2), never a broken-image
    treatment.

    Presented in the same rounded-corner, badge-labeled card style as
    `_build_before_after_block` (client-directed, referencing a
    competitor report sample) — side by side rather than stacked, each
    card carrying a short "CROP"/"ANNOTATION" badge plus its own full
    caption (source pose) below. Unlike Before/After's one shared label,
    each of these photos has independently meaningful caption text, so
    the per-photo caption stays instead of collapsing to one shared line.
    The whole row is wrapped in a single `KeepTogether` so the group
    moves to a new page together if it doesn't fit — previously each
    image was its own independent `KeepTogether`, which let two images
    belonging to the same feature land on two different pages, one of
    them alone with mostly blank space below it — confirmed in a real
    generated report.
    """
    if not assets:
        return []
    cells: list[Any] = []
    for asset in assets:
        is_annotation = asset.get("asset_type") == "annotation"
        photo = _badge_photo_flowable(
            asset.get("bytes"),
            _BEFORE_AFTER_CARD_WIDTH,
            _BEFORE_AFTER_CARD_HEIGHT,
            "ANNOTATION" if is_annotation else "CROP",
        )
        if photo is None:
            continue
        label = _ANALYSIS_ANNOTATION_LABEL if is_annotation else _ANALYSIS_CROP_LABEL
        source_pose = asset.get("source_pose")
        pose_display = _POSE_LABELS.get(str(source_pose), str(source_pose)) if source_pose else "original photo"
        caption_text = f"{label} — from {pose_display}"
        cell = [photo, Spacer(1, 4), Paragraph(caption_text, styles["Caption"])]
        if is_annotation:
            cell += [Spacer(1, 2), Paragraph(_ANNOTATION_LEGEND_TEXT, styles["Caption"])]
        cells.append(cell)
    if not cells:  # every asset failed to decode
        return []
    evidence_table = Table(
        [cells],
        colWidths=[_BEFORE_AFTER_CARD_WIDTH + 0.2 * inch] * len(cells),
    )
    evidence_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    evidence_table.hAlign = "LEFT"  # reportlab default is CENTER — see `_build_score_table`
    return [KeepTogether([Paragraph("Additional Evidence", styles["H3"]), evidence_table])]


def _build_before_after_block(
    styles: dict[str, ParagraphStyle], entry: Mapping[str, Any] | None
) -> list[Any]:
    """P2-PDF-005: Before/After for one feature, unlocked-only (the caller,
    `ReportService`, only ever populates `entry` for an unlocked analysis
    with a `generated` attempt — this function renders whatever it's
    given). Before/After is always two visibly separate images with the
    After image's AI-generated label always present (§11.1, §13.3) — never
    rendered from one image alone.

    Presented side by side as matched, rounded-corner cards with a
    "BEFORE"/"AFTER" badge overlaid on each — client-directed styling,
    referencing a competitor report sample, in place of the earlier
    stacked-thumbnail-with-caption-below treatment.
    """
    if not entry:
        return []
    before_photo = _badge_photo_flowable(
        entry.get("before_bytes"), _BEFORE_AFTER_CARD_WIDTH, _BEFORE_AFTER_CARD_HEIGHT, "BEFORE"
    )
    after_photo = _badge_photo_flowable(
        entry.get("after_bytes"), _BEFORE_AFTER_CARD_WIDTH, _BEFORE_AFTER_CARD_HEIGHT, "AFTER"
    )
    if before_photo is None or after_photo is None:
        return []
    label = entry.get("label") or _AI_GENERATED_LABEL
    pair_table = Table(
        [[before_photo, after_photo]],
        colWidths=[_BEFORE_AFTER_CARD_WIDTH + 0.2 * inch] * 2,
    )
    pair_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    pair_table.hAlign = "LEFT"  # reportlab default is CENTER — see `_build_score_table`
    # Kept as one unbreakable unit across a page break (§13.2/§18.2).
    return [
        KeepTogether(
            [
                Paragraph("AI-Generated Visualization", styles["H3"]),
                Paragraph(label, styles["CaptionBold"]),
                pair_table,
                Paragraph(
                    "Illustrative simulation only — not a guaranteed real-world outcome.",
                    styles["Caption"],
                ),
            ]
        )
    ]


def _build_feature_section(
    styles: dict[str, ParagraphStyle],
    key: str,
    feature_content: Any,
    crop_bytes: bytes | None,
    score_entry: Mapping[str, Any] | None = None,
    derived_assets: list[Mapping[str, Any]] | None = None,
    before_after_entry: Mapping[str, Any] | None = None,
) -> list[Any]:
    name = _FEATURE_DISPLAY_NAMES[key]
    header_block: list[Any] = [Paragraph(name, styles["H1"])]

    # P2-PDF-003: three-state score/status (`scoring.feature_scores`) takes
    # over from the legacy flat `score` field whenever the scoring engine
    # has actually run for this analysis — kept together with the Feature
    # Header so neither is ever orphaned across a page break (§18.2).
    if score_entry is not None:
        header_block.append(Paragraph(_score_status_text(score_entry), styles["H3"]))
    story: list[Any] = [KeepTogether(header_block)]
    story += _build_crop_image(styles, key, crop_bytes)

    if not isinstance(feature_content, Mapping):
        story.append(
            Paragraph("A full analysis for this feature area is not yet available.", styles["Body"])
        )
        story += _build_derived_evidence_block(styles, derived_assets)
        story += _build_before_after_block(styles, before_after_entry)
        return story

    if score_entry is None:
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

    # P2-PDF-004: multi-angle observations — mandatory content wherever the
    # narrative layer surfaces it, absent (not a placeholder) otherwise.
    multi_angle_observations = feature_content.get("multi_angle_observations")
    if multi_angle_observations:
        story.append(Paragraph(str(multi_angle_observations), styles["Body"]))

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

    # P2-RPTUI-010 parity: three-tier recommendations take over from the
    # flat legacy list whenever the narrative layer provides them; no
    # fourth tier is introduced (`PHASE2_REPORT_DESIGN_SPEC.md` §15.3).
    recommendation_tiers = feature_content.get("recommendation_tiers")
    if isinstance(recommendation_tiers, Mapping) and any(
        recommendation_tiers.get(tier_key) for tier_key, _ in _RECOMMENDATION_TIER_LABELS
    ):
        for tier_key, tier_label in _RECOMMENDATION_TIER_LABELS:
            items = recommendation_tiers.get(tier_key)
            if not items:
                continue
            story.append(Paragraph(tier_label, styles["H2"]))
            for item in _as_list(items):
                story.append(Paragraph(f"• {item}", styles["Body"]))
    else:
        recommendations = feature_content.get("recommendations")
        if recommendations:
            story.append(Paragraph("Recommendations", styles["H2"]))
            for item in _as_list(recommendations):
                story.append(Paragraph(f"• {item}", styles["Body"]))

    story += _build_derived_evidence_block(styles, derived_assets)
    story += _build_before_after_block(styles, before_after_entry)

    before_after_note = feature_content.get("before_after_note")
    if before_after_note:
        story.append(Paragraph(str(before_after_note), styles["Body"]))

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
    table.hAlign = "LEFT"  # reportlab default is CENTER — see `_build_score_table`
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
