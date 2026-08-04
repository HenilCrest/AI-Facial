# Report Design Specification

### AI Facial Analysis Platform — Design System for the Generated PDF Report (v1.0)

---

## 0. How to Read This Document

This document is a **design specification**, not an implementation guide. It defines *what the report must look like and why*, so that any engineer or AI agent — regardless of which PDF rendering technology is chosen — can produce a visually and structurally identical report without ever seeing a reference document again.

It complements, and deliberately does not duplicate:

| Document | Owns |
|---|---|
| `BRD.md` / `PRD.md` | Business requirements, what the report must contain at a functional level |
| `ARCHITECTURE.md` §4.8 | The Report Generator module's technical responsibilities and pipeline position |
| `DATABASE.md` | How `analysis_content` is persisted and versioned |
| `API_SPEC.md` §8.12/§8.13 | How report content and the PDF file are served |
| `ONBOARDING_QUESTIONNAIRE_SPEC.md` | How questionnaire answers map to report emphasis/prioritization |
| **This document** | Every visual, branding, typographic, layout, and UX decision the rendered report must follow |

A reference report (a competitor's expert-reviewed protocol report) was reviewed during the creation of this document **strictly as a category benchmark** — to understand what a premium, credibility-driven facial analysis report generally looks like. No wording, imagery, iconography, color values, layout grid, or brand asset from that reference has been reused. Every decision below is original and independent, chosen because it fits our own product, our own AI-generated (not human-reviewed) positioning, and our own brand.

---

## 1. Purpose

### 1.1 Why This Document Exists

`TASKS.md` (TASK-4.5) explicitly flags that **no client branding was ever confirmed**, and instructs the team to build a clean, neutral, re-skinnable default. That decision was correct for the *application UI*, which is low-stakes and easy to re-skin later. The **PDF report is different**: it is the single paid deliverable the user receives, it is downloaded and kept, and it is the primary evidence of the platform's credibility (`BRD.md` §6 — "credible, self-service alternative to premium, expert-reviewed" services). A generic or inconsistent report undermines the platform's core business goal regardless of how good the underlying AI analysis is.

This document exists to remove that ambiguity permanently: to give the report its own considered, production-grade design identity, independent of whatever theme tokens the marketing site or dashboard eventually use.

### 1.2 Goals

- Define a complete, self-consistent visual language for the report, usable immediately without further client input.
- Make every page type, component, and content pattern specified precisely enough that two different engineers (or an engineer and an AI agent) working independently would produce visually indistinguishable reports.
- Ensure the design communicates **scientific credibility and premium care** despite being fully AI-generated with no human reviewer (an explicit, disclosed constraint per `BRD.md` §11).
- Ensure the design survives the two structural facts of this product: report length varies (11 feature areas, but questionnaire answers change depth/emphasis per `ONBOARDING_QUESTIONNAIRE_SPEC.md`), and there is no human layout reviewer — the renderer must never produce a broken page unassisted.

### 1.3 Scope

Covers the **downloadable, unlocked PDF report** (`ARCHITECTURE.md` §4.8) end to end: cover through appendix, every component used inside it, and the rules that keep it print-safe. Where the in-app "report view" (the on-screen, non-PDF rendering of the same `analysis_content`, per `ARCHITECTURE.md` §4.8) reuses the same components, that reuse is noted — but the web app's general UI chrome (navigation, dashboard, questionnaire screens) is out of scope.

### 1.4 Non-Goals

- Does not define frontend component code, CSS, PDF library choice, or rendering pipeline — that belongs to whichever engineer implements `TASK-4.5`-adjacent report rendering work.
- Does not redefine `analysis_content`'s JSON schema — this document assumes that schema exists and focuses only on how each field is *presented*.
- Does not set marketing site or dashboard branding — those may share this design language later, but this document's authority is scoped to the report artifact only.
- Does not make legal/medical-disclaimer *wording* decisions beyond placement and visual treatment — exact disclaimer copy is a legal/product sign-off item, not a design one.

---

## 2. Design Philosophy

| Principle | What it means in this report | Why it exists |
|---|---|---|
| **Clinical, not clinical-cold** | Structured, measured, evidence-presenting layout — but warmed with generous white space and a human tone in copy, not a lab printout | The product's credibility rests on feeling like a scientific assessment (`BRD.md` §6), but a sterile, purely clinical report reads as impersonal for what is, for the user, an emotionally personal topic (their own face) |
| **Premium minimalism** | Few colors, deliberate hierarchy, no decorative clutter, generous margins | Premium services signal quality through restraint, not ornamentation; every extra visual element competes with the analysis for attention |
| **Evidence-first** | Every claim (a score, a recommendation) is paired with a visual measure — a chart, a bar, a badge — never text alone | Reinforces "this came from analysis," not "this is generic advice," which is the core trust gap an AI-only report must close |
| **Calm confidence** | Muted, low-saturation palette; no alarm-red used for anything but genuine warnings | The subject matter (a user's own appearance) is sensitive; a design that feels urgent or judgmental erodes trust and can read as manipulative |
| **Consistent modularity** | The report is built from a small set of reusable components (§9), never bespoke one-off layouts per feature area | With 11 feature areas and a variable-depth questionnaire-driven report, only a modular system stays coherent and maintainable |
| **Print-first digital document** | Every layout decision assumes the user may print it, even though delivery is a PDF download | Users treat "your results" documents as things worth printing/archiving; a design that only works on-screen fails a real use case |
| **Radical readability** | High contrast body text, short paragraphs, no dense walls of AI-generated prose | AI-generated analysis text tends toward verbose; the design must actively counteract that with generous line-height and hard paragraph-length conventions (§5) |

---

## 3. Branding Guidelines

### 3.1 Brand Identity

The report should feel like a **premium AI health & aesthetics platform** — closer in register to a modern diagnostic lab report or a high-end skincare consultation than to a marketing brochure or a medical chart. It should never look like a generated PDF invoice, and never look like a slide deck exported to PDF.

### 3.2 Logo Placement

- **Cover page:** logo centered or top-aligned, sized as the single largest brand element on the page, never competing with the user's name or report title for primary visual weight.
- **Interior pages:** a small monochrome (single-color) logo mark in the header, left-aligned, no larger than the page title text next to it. The full-color logo appears only on the cover and the closing page.
- Never place the logo over a photograph or a chart. Never stretch, rotate, or recolor it outside approved brand colors.
- **Implementation (v1.1, extended v1.2):** the confirmed brand identity is **MyFace**, using the same hand-authored viewfinder-bracket-and-face mark already shipped in the app UI (`frontend/src/components/layout/Logo.tsx`). The PDF redraws this mark with `reportlab`'s own vector primitives rather than importing the SVG asset — there is no SVG-rendering dependency anywhere else in the backend, and one small header-scale mark doesn't justify adding one. Two renderings exist, matching the two placements this section already specifies: `_draw_logo_mark` (canvas-drawn, small, repeats in every interior header) and `_logo_drawing` (a flowable `Drawing`, large, used once on the Cover page per v1.2's client-requested sizing). Any future update to the app's logo mark should be mirrored in both.

### 3.3 Brand Voice (as expressed visually)

- Confident but not clinical-cold; precise but not intimidating.
- Visual voice favors *statements with evidence* (a score next to a claim) over *decoration*.
- No exclamation points, no "salesy" callout styling (starbursts, bright banners, countdown-style urgency) anywhere in the report — this is a results document, not a marketing asset.

### 3.4 Design Consistency

- One typeface family for headings, one for body (§5). No third typeface is introduced anywhere, including in charts.
- One corner-radius value for cards, one for badges/tags — never mixed within the same document.
- One icon style (§3.6) used everywhere; never mix filled and outline icon sets.

### 3.5 White Space Philosophy

White space is treated as an active design element, not leftover space:

- Section breathing room signals "this is a new, considered topic," which matters when 11 feature areas are presented back-to-back.
- Generous space around scores and key numbers makes them read as *findings*, not filler.
- Never fill a page fully edge-to-edge with content; the print-safe margin (§6) is a hard floor, not a target to fill up to.

### 3.6 Icon Style

- Thin-line (outline), single-weight stroke icons, no fill, consistent stroke width across the whole set.
- Icons are used only to aid scanning (feature-area markers, section markers, status indicators) — never as decoration with no informational purpose.
- Icons always pair with a text label at first use on a page; icon-only communication is avoided for accessibility (§15).

### 3.7 Illustration Style

- No cartoon or flat-illustration figures of faces or people — this would undercut the "scientific analysis" positioning.
- Where a non-photographic face diagram is needed (e.g., a generic facial landmark map used to explain a concept, not the user's own photo), use a simple, clinical, single-line-weight vector diagram in the neutral palette (§4) — never colorful or stylized.

### 3.8 Photography Style

Governs the user's own uploaded photo and any annotated derivative of it (see §10 for full image rules):

- Presented cropped and lightly color-corrected for consistency (exposure/white balance normalization only — never a beautifying filter, which would compromise analysis integrity).
- Always presented on a neutral, single-color card background — never a busy or colored backdrop that could bias perception of skin tone or feature contrast.
- Annotation overlays (landmark points, measurement lines) use a single consistent accent color across the whole report, distinct from any text color, so they read as "measurement," not "correction" or "warning."

---

## 4. Color System

Colors are defined by **role**, not as a fixed swatch to drop in anywhere. Exact hex values are an implementation decision (`TASK-4.5`'s theme token file); this section defines what each role must accomplish and when to reach for it.

| Role | Usage guidance | Why |
|---|---|---|
| **Primary (brand ink)** | A single deep, low-saturation tone (near-charcoal or deep navy family, not pure black) used for all primary headings, the cover background field, and primary UI chrome inside the report (header/footer rules, section markers) | Pure black reads harshly in print and feels closer to a legal document than a premium consultation; a deep, warm-neutral ink feels considered |
| **Secondary (brand accent)** | One warm, muted accent (e.g., a restrained gold/bronze or deep clay tone) used sparingly for the highest-priority signal only: the cover title treatment, primary score emphasis, and the single "most important" badge type | Scarcity is what makes an accent color meaningful — if it appears everywhere it stops signaling importance |
| **Tertiary / supporting neutral** | A warm off-white/cream (never stark white) as the dominant page background | Stark white next to photography reads clinically cold and can make skin tones look inconsistent page to page; warm off-white is kinder to photography and easier to read for long sessions |
| **Success** | Muted sage/forest green, used only for "within normal/healthy range" or "positive trend" indicators | Must be calm, not celebratory-bright, to stay consistent with the "calm confidence" philosophy (§2) |
| **Warning** | Muted amber/ochre, used only for "worth monitoring" indicators — never for a full-page treatment | Amber signals attention without alarm; reserved because overuse trains the reader to ignore it |
| **Danger / flag** | A single desaturated red-brown, used **only** for content explicitly marked as requiring professional follow-up, and always paired with the medical disclaimer treatment (§13) | Kept rare and always tied to the disclaimer so it never reads as a diagnosis, only as "raise this with a professional" |
| **Neutral palette (grays)** | A 4–5 step gray scale (from body-text gray down to a faint divider gray) derived from the primary ink at reduced opacity, not a separate cold gray | Keeps every neutral tonally related to the brand ink instead of looking like a generic UI gray imported from a component library |
| **Background — page** | Warm off-white (see Tertiary above) | Consistency and photography compatibility |
| **Background — cards** | A slightly lighter or slightly darker step off the page background (never a hard white card on an off-white page, which reads as a mismatched template) | Cards should feel like they belong to the same paper, not pasted-on UI widgets |
| **Borders / dividers** | Faint neutral gray at low opacity; never the accent color, never black | Dividers should organize, not compete for attention |
| **Charts** | Primary ink + secondary accent + one or two supporting neutrals only; success/warning/danger colors are reused for chart value-coding rather than introducing chart-only colors | A reader should never have to learn a second color vocabulary just for charts |
| **Recommendation priority colors** | Three-step scale from the neutral palette through amber to the danger tone, used consistently for "Consider / Recommended / Priority" tiers (§13) | Gives recommendations an at-a-glance priority read without needing to re-read every card |

**Rule:** no more than **6 colors total** (ink, accent, off-white, success, warning, danger) plus their tints/shades should ever appear on one page. If a new page type seems to need a 7th color, that's a signal the layout needs simplifying, not the palette expanding.

---

## 5. Typography

| Level | Role | Guidance |
|---|---|---|
| **H1 — Report/Section Title** | Cover title, major section dividers (e.g., a feature-area opening page) | Serif or a distinctive display sans (one choice, used nowhere else), largest size in the document, generous letter-spacing at large sizes for a premium feel |
| **H2 — Page/Subsection Heading** | Feature-area page titles, "Summary," "Recommendations," etc. | Same family as body, heavier weight, clear size step down from H1 — never the same size as H1 |
| **H3 — Component Heading** | Card titles, chart titles, table titles | Body family, medium weight, small-caps or letter-spaced treatment permitted for a "label" feel |
| **Body text** | Analysis paragraphs, descriptions | A humanist sans-serif chosen for high legibility at small sizes and comfortable long-form reading; regular weight; never condensed |
| **Captions** | Image captions, chart footnotes, source notes | Body family, smaller size, secondary-gray color, never smaller than an accessible minimum (§15) |
| **Charts / data labels** | Numbers on charts, axis labels | A tabular-numeral variant of the body or a monospace accent face **only** for numerals (scores, measurements) so figures align cleanly in columns |
| **Tables** | Cell content | Body family at caption size; header row uses H3 treatment |
| **Footnotes / legal** | Disclaimer text, confidentiality notice | Smallest permitted size, secondary-gray, body family |

**Spacing & rhythm rules:**

- Line height: body text set generously (roughly 1.5–1.6× font size) to counter the density of AI-generated analysis prose.
- Paragraph spacing: a full blank-line equivalent between paragraphs; never rely on indentation alone.
- Heading-to-body spacing is always larger than paragraph-to-paragraph spacing, so hierarchy is felt, not just seen.
- Font weights: exactly three weights used document-wide (regular, medium, bold-for-H1-only). Introducing a fourth weight is not permitted.
- Emphasis: bold for terms/values the reader should scan for; italics reserved for the rare direct quote or defined term on first use — never for whole sentences or disclaimers (which use color/size treatment instead, §13).

---

## 6. Grid System

| Aspect | Rule |
|---|---|
| **Page size** | Standard A4/Letter-compatible layout (choose one as the implementation default; design tolerances below must work for both) |
| **Margins** | Wide, uniform outer margin on all four sides — generous enough that the print-safe margin (below) is naturally satisfied; never tightened to fit more content |
| **Print-safe margin** | An additional inner safety margin beyond the visual margin, so home/office printers that can't print edge-to-edge never clip content; nothing structurally important (text, chart edges, image edges) may sit inside this safety zone |
| **Columns** | A 12-column-equivalent underlying grid for layout math; most content pages use a simple 1-column (full-width prose) or 2-column (image + text) composition — never more than 2 content columns, to preserve print readability |
| **Alignment** | Left-aligned body text throughout (never justified, which creates uneven word-spacing "rivers" in narrow print columns); numerals in tables/charts right- or decimal-aligned |
| **Spacing scale** | A single consistent spacing unit and its multiples (e.g., a base unit doubled/tripled) used for every margin, padding, and gap in the document — no arbitrary one-off spacing values |
| **Responsive behavior** | Not applicable to the PDF itself (fixed page size), but the same `analysis_content` render on-screen (the in-app report view) must reflow this same grid logic to common breakpoints without changing component identity |

---

## 7. Page Layout Rules

Each page type below is a distinct template. A report is assembled by sequencing these templates; no page mixes two templates' rules.

### 7.1 Cover Page
- **Purpose:** first impression; establishes premium credibility before any content is read.
- **Components:** logo, report title, user's name, generation date, a subtle brand motif (not a stock photo).
- **Layout:** generous negative space, brand-accent title treatment, no charts or photos on this page.
- **Hierarchy (v1.2):** logo + "MyFace" wordmark (large, top-centered — §3.2's "single largest brand element on the page") > report title > user name > date/metadata, in that visual order. Report ID is not part of this page at all (§8's v1.2 amendment).

### 7.2 Disclaimer Page
- **Purpose:** sets expectations that this is an AI-generated assessment, not a medical diagnosis, satisfying the disclosed no-human-review constraint (`BRD.md` §11).
- **Components:** disclaimer heading, full disclaimer body text, confidentiality note.
- **Layout:** single column, generous line-height, no imagery — this page's seriousness is communicated through restraint, not styling.

### 7.3 Introduction Page
- **Purpose:** frames how to read the report and what informed it (photo + the questionnaire's stated goal, per `ONBOARDING_QUESTIONNAIRE_SPEC.md` §Section 2).
- **Components:** short intro copy, a compact summary of inputs used (not raw question dump — a synthesized "what we considered").
- **Layout:** 2-column: intro copy left, a small "inputs considered" info card right.

### 7.4 Table of Contents
- **Purpose:** navigation for a document whose length varies by user (depth varies with questionnaire prioritization).
- **Components:** section list with page numbers, visually grouped by (a) summary, (b) feature areas in priority order, (c) closing/appendix.
- **Layout:** single column, generous row spacing, dot-leader or aligned page numbers.

### 7.5 Overview / Summary-of-Findings Page
- **Purpose:** the "executive summary" — likely the most-read page after the cover.
- **Components:** an overall score or synthesis statement, a compact chart (e.g., radar chart across feature areas), top 2–3 highlighted findings.
- **Layout:** chart-forward; the single largest visual element on this page is the summary chart, not text.

### 7.6 Feature-Area Pages (×11: Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears)
- **Purpose:** the core deliverable — one structured deep-dive per confirmed feature area.
- **Components:** feature header (icon + name + priority badge if flagged by questionnaire), relevant image crop (v1.1: implemented as a plain photographic close-up per §10.1 — not landmark-overlay-annotated; "annotated image" with overlay markers, §3.8/§10, remains a separate, not-yet-implemented component this row's wording anticipated but doesn't require), a score/metric card, analysis body text, a recommendation block (§13).
- **Layout:** consistent template reused for all 11 areas so the reader develops pattern-recognition after the first one; only content density varies (per questionnaire-driven depth), never the structural layout.
- **Hierarchy:** feature name > image > score/visual > analysis text > recommendations.

### 7.7 Summary Page (Closing Synthesis)
- **Purpose:** ties the 11 feature-area findings back into one coherent narrative and next-step list.
- **Components:** key takeaways, strengths, areas for improvement, action items (§14).
- **Layout:** structured card grid, not free prose — this page must be scannable in under a minute.

### 7.8 Closing Page
- **Purpose:** brand close-out, not a data page.
- **Components:** thank-you/closing statement, logo, generation metadata, support/contact reference if applicable.
- **Layout:** mirrors the cover page's restraint and negative space.

### 7.9 Appendix
- **Purpose:** methodology notes, glossary of terms, and the full disclaimer text if not already standalone.
- **Components:** glossary table, methodology summary, versioning footnote.
- **Layout:** dense but organized — this is the one page type where a compact, table-heavy layout is appropriate, since it is reference material, not narrative.

---

## 8. Header & Footer Specification

Applies to every interior page **except** the cover and closing pages (which use their own full-bleed treatment, §7.1/§7.8).

| Element | Placement | Notes |
|---|---|---|
| **Logo (mark only)** | Header, left | Small, monochrome — see §3.2 |
| **Report title** | Header, center or right (opposite the logo) | Short form only (e.g., a fixed short title), never the full cover title treatment |
| **Page number** | Footer, right or center | Format: current page and total (e.g., "Page X of Y") so the reader always knows how much remains — important given variable report length |
| **User name** | Footer, left | First name or full name per privacy preference — ties every physical/printed page back to its owner |
| **Generation date** | Footer, left, next to user name | Date only, not timestamp — a report is a point-in-time artifact |
| **Version** | *(omitted from running footer — client-directed 2026-08-04)* | Schema / template version remains in the Appendix footnote only; the footer shows the generated date alone so it stays clean. |
| **Confidentiality notice** | Footer, smallest text, center | A short standing line indicating this is a personal, confidential document — same wording every page, never varied |
| **Footer branding** | Footer, opposite the confidentiality notice | Minimal wordmark or none — the header logo is sufficient; avoid branding twice per page |

Header and footer content **repeats identically on every interior page** (print optimization requirement, §16) so headers/footers never shift or disappear across a page break.

**Report ID is deliberately not a header/footer element (v1.1 clarification).** The table above has no row for it, by design: the running header identifies the *product* (logo + "MyFace" wordmark), not the individual report instance. (An earlier PDF implementation pass had drifted from this table by printing `Report {id}` in the header; that was a bug in the code, not a change to this spec, and has been corrected.)

**Report ID is not printed on any page at all (v1.2 amendment, client-requested).** `Report ID` remains required **Report Metadata** (`REPORT_TEMPLATE.md` §4, "used for support/troubleshooting reference"), but per an explicit client request it is no longer rendered as visible text anywhere in the report — including the Cover page and Appendix, where v1.1 had placed it. It is retained only as the PDF's own document-level `/Subject` metadata field (visible via a PDF viewer's "File > Properties," never on a printed/rendered page) — `backend/app/modules/report/pdf_generator.py`'s `generate_report_pdf` sets this when building the document. This still satisfies the Report Metadata requirement's stated purpose (support reference) without a visible on-page footprint.

**User name in the footer is not yet implemented.** This platform's guest-compatible session model (`DATABASE.md` §5.1) has no display-name field, so the footer's "User name" row currently has no source data — the implementation falls back to the Report Metadata neutral-value rule (`REPORT_TEMPLATE.md` §4: "Your Report") on the Cover page only, and the footer omits this element entirely rather than printing a placeholder. Revisit if/when Open Item #1 (`CLAUDE.md` §19) resolves toward an account model with a captured name.

---

## 9. Component Library

Each component below is defined once and reused everywhere it applies — never redesigned per feature area.

| Component | Purpose | Content | When to use | When NOT to use |
|---|---|---|---|---|
| **Information Card** | Present a self-contained fact or context note | Icon/label + short body text | Supplementary context (e.g., "what we considered" on the intro page) | Never for a primary finding — use Metric or Analysis Card instead |
| **Metric / Score Card** | Present a single quantified finding | Label, numeric or graded value, small supporting visual (bar/dial) | Every feature area's headline measurement | Never for qualitative-only findings with no measure |
| **Analysis Card** | Present the AI-generated narrative for a feature area | Heading + body paragraph(s), length varies by questionnaire depth | The core text block on each feature-area page | Never mixed with a recommendation inside the same card — keep finding and action visually separate |
| **Recommendation Card** | Present one actionable suggestion | Priority badge, short title, short description, optional confidence indicator | Inside the recommendation block of a feature-area page or the closing summary | Never stacked more than the priority-tiering allows (§13) on a single page — split across pages instead |
| **Summary Card** | Present one line-item inside a grouped summary (strength / improvement / action item) | Short label + one-line description | Closing Summary Page (§14) | Never used for a full paragraph of analysis — that belongs in an Analysis Card |
| **Alert / Flag Card** | Present a "raise this with a professional" flag | Danger-tone treatment, disclaimer micro-copy, short description | Only when a finding is explicitly flagged for professional follow-up | Never for a routine or low-priority recommendation — reserve strictly, or it loses meaning |
| **Quote / Callout Card** | Highlight one especially notable sentence from the analysis | Larger type treatment of a short excerpt | Sparingly, at most once per feature area, to break up long text pages | Never for disclaimer or legal text (which has its own treatment, §13) |
| **Score/Chart Component** | Visualize one or more metrics | See §11 | Overview page and feature-area headline metric | Never purely decorative — every chart must map to real `analysis_content` data |
| **Section Header** | Mark the start of a major section (e.g., "Findings by Feature Area") | H1/H2 treatment + optional icon | Once per major structural section | Never repeated mid-section |
| **Feature Header** | Mark the start of one of the 11 feature-area pages | Icon + feature name + optional priority badge | Top of every feature-area page | Never used for any non-feature-area page |
| **Badge** | Compact status/priority marker | Single short word/phrase, color-coded per §4 | Priority tiers, "flagged" markers | Never for long text — badges truncate rather than wrap |
| **Tag** | Compact categorical marker | Single short word/phrase, neutral color | Categorizing content (e.g., linking a recommendation to a questionnaire-derived concern) | Never color-coded by priority — that's the Badge's job, keeping the two visually distinct |
| **Divider** | Separate content within a page without a full section break | Thin rule, neutral color | Between an Analysis Card and its Recommendation block | Never between unrelated content that should instead be a full Section Header break |
| **Callout** | Draw attention to a short standalone note (not a quote from analysis) | Icon + short text, tinted background matching its semantic color (info/success/warning) | Methodology notes in the appendix, brief contextual asides | Never for primary findings — those live in Metric/Analysis Cards |

---

## 10. Image Guidelines

| Image type | Guidance |
|---|---|
| **Before image (baseline upload)** | The user's validated upload, lightly normalized (see §3.8); always the reference point other images are compared against, when comparison content exists |
| **After / projected image** | Out of scope for the current confirmed feature set (`PRD.md` §9 does not include AI-generated visual previews in Phase 1 — that is a Phase 2 discussion item per `BRD.md` §7); if introduced later, must follow the same normalization and framing rules as the before image so the two are visually comparable |
| **Profile image (front)** | Centered crop, consistent headroom, always presented at the same crop ratio across all users' reports |
| **Side profile** | Same crop discipline as front profile; used only where the feature area benefits from a side view (e.g., Nose, Jaw, Chin, Neck) |
| **Close-up** | Used only where feature-level detail matters (e.g., Skin, Brows, Lips); cropped tightly enough to show the feature without losing anatomical context. **v1.1: this is now every one of the 11 Feature-Area Pages (§7.6), not a subset** — each page's Analysis Card is paired with a close-up crop of that specific facial region from the user's own uploaded photo, so the written finding always has a visual anchor next to it. |
| **Annotated image (landmark/measurement overlay)** | Single consistent overlay color (§3.8); overlay lines are thin and precise, never thick or "sketchy"; always paired with a caption naming what's being measured |
| **Heatmap** | If used (e.g., for a skin-concern density visualization), uses a single-hue gradient from the neutral palette through the accent color — never a full rainbow/thermal gradient, which reads as alarming and is not accessible for color-blind readers |
| **Landmark overlay** | Points and connecting lines only, no numeric labels cluttering the face itself — numeric detail belongs in an adjacent Metric Card, not overlaid on the photo |
| **Cropping** | Consistent aspect ratio *within* a given feature area across every report (e.g., every user's Eyes crop follows the same framing logic) — **amended in v1.1**: the crop *shape* is allowed to differ *between* feature areas, since the areas themselves are naturally different shapes (a wide, short eye region vs. a narrow, tall chin region). Forcing one uniform ratio across all 11 areas would mean padding or stretching most of them away from their actual anatomy; anatomically-honest framing per area serves the reader better than a rule written before the platform could crop per-region at all. |
| **Aspect ratio** | Fixed ratio per image type (e.g., a portrait ratio for full-face crops, a wider ratio for jaw/neck side profiles); for the per-feature close-ups (v1.1), the ratio is derived from the landmark-based bounding box for that area (`backend/app/modules/report/image_crops.py`) rather than a hand-picked fixed ratio, then scaled to fit the page column without distortion (never stretched off its source aspect ratio). |
| **Image quality** | High enough resolution to survive print without visible pixelation at the largest size used in the report |
| **Compression** | Balanced for file size vs. quality so the final PDF stays a reasonable download size, without visible compression artifacts on skin tones |
| **Alignment** | Images align to the same grid columns as text (§6) — never floated arbitrarily |
| **Captions** | Every image has a caption (Caption typographic style, §5) stating what it shows; captions never editorialize ("great improvement potential here") — they're descriptive only |

### 10.1 Per-Feature Close-Up Crops (v1.1)

Implementation detail for the "Close-up" row above, since this is now a report-wide, always-on component rather than an occasional one:

- **Source:** the user's own uploaded photo — never a stock, generic, or illustrative image (`ARCHITECTURE.md` §9's sensitive-data posture treats the photo as personal data; a substitute image would misrepresent whose face is being analyzed).
- **Region:** derived from facial landmark detection re-run against the original photo at report-render time (`backend/app/modules/report/image_crops.py`) — never a hand-picked or manually-annotated region.
- **Coverage limitation (honest, not hidden):** the platform's landmark model only has real, dedicated points for Eyes, Brows, Nose, and Lips. Hair, Ears, Neck, Cheeks, Jaw, Chin, and Skin have no dedicated landmarks in that model at all, so their crop regions are a geometric approximation extrapolated from the nearest trusted points (e.g. "Hair" is the region above the forehead point). This is a defensible, clearly-labeled heuristic — the same posture already taken for the `face_shape` classifier in `backend/app/modules/analysis/cv/opencv_service.py` — not a validated segmentation, and carries the same "flag for product/design sign-off" status that heuristic already has (`CLAUDE.md` §11).
- **Fallback:** if the photo can't be re-read or no single face can be re-detected in it, the affected feature page(s) simply render without a crop — never a broken layout, a placeholder graphic, or a blocked report (`REPORT_TEMPLATE.md` §12's graceful-degradation rule, applied to this image the same as any other optional field).
- **Caption:** a fixed, descriptive line naming the region shown (e.g., "Detail from your uploaded photo — eyes region."), matching the "never editorialize" rule above.

---

## 11. Charts

| Chart type | Use for | Guidance |
|---|---|---|
| **Radar chart** | Overview page: at-a-glance standing across all 11 feature areas | One data series per report (the user's own scores) unless a benchmark/reference band is explicitly part of the confirmed scope; axis labels use feature-area names, not abbreviations |
| **Progress indicator / score bar** | Individual feature-area headline metric | Simple horizontal or radial fill, labeled with the value as a number (never make the reader infer a number from fill length alone) |
| **Score badge** | Compact numeric or graded (e.g., letter/tier) summary | Paired with a one-word qualitative label ("Balanced," "Notable") so a bare number never stands without context |
| **Comparison chart** | Only if the confirmed scope includes any before/after or benchmark comparison (currently not in Phase 1 scope, see §10) | Reserved for future extensibility (§18); must reuse the same axis and color conventions as the radar chart |
| **Trend chart** | Only relevant if a user has multiple historical reports (the dashboard, per `ARCHITECTURE.md` §4.9, supports multiple reports over time) | Simple line chart, one line per metric, using the neutral/accent palette only |

**Cross-chart rules:**
- Color usage: chart series always draw from the defined color roles (§4) — never introduce a chart-only color.
- Legend placement: directly adjacent to the chart (never on a separate page or requiring the reader to flip back).
- Sizing: charts scale to their column width (§6) but never stretch to distort aspect ratio.
- Spacing: a chart and its caption/legend are always kept together (§17) and never split by a page break.

---

## 12. Tables

Used sparingly (mainly the Appendix's glossary/methodology content, §7.9, and any structured questionnaire-inputs summary on the Introduction page).

| Aspect | Rule |
|---|---|
| **Borders** | Minimal — a top/bottom rule for the header row and a faint row divider only; no full cell-grid boxing |
| **Alternating rows** | A very subtle background tint on alternate rows for readability in longer tables (glossary), never used in short (≤4 row) tables where it adds no scanning benefit |
| **Alignment** | Text left-aligned; numerals right- or decimal-aligned |
| **Padding** | Generous vertical padding per row — tables should never feel cramped, consistent with the "premium minimalism" philosophy (§2) |
| **Responsiveness** | Not applicable to fixed-page PDF; the on-screen report view should allow horizontal scroll for any table wider than its container rather than shrinking text below the accessible minimum (§15) |
| **Overflow handling** | A table that would split across a page break is either intentionally paginated with a repeated header row, or resized to fit — a table row is never silently cut mid-row (§17) |

---

## 13. Recommendation Sections

Recommendations are the most action-oriented content in the report and get the most explicit visual rules.

| Aspect | Rule |
|---|---|
| **Priority levels** | Exactly three tiers — e.g., *Consider*, *Recommended*, *Priority* — each with its own badge color from the three-step scale defined in §4; never a fourth ad-hoc tier |
| **Visual importance** | Priority tier drives badge color and card border weight only — never font size, so the page stays typographically calm even when it contains an urgent flag |
| **Ordering** | Within a feature area, recommendations are ordered highest-priority first; across the report, the Summary Page (§14) re-surfaces only the highest-tier items across all 11 areas |
| **Grouping** | Recommendations are grouped by feature area on their own page, and by priority tier on the Summary Page — never mixed groupings on the same page |
| **Medical disclaimer placement** | A short, consistent disclaimer micro-copy line sits directly beneath any *Priority*-tier recommendation or Alert/Flag Card — never only once at the start of the document for that specific content; the standing full disclaimer (§7.2) covers the report generally, but a specific flagged item repeats a short reminder inline |
| **Confidence indicators** | Where the AI pipeline exposes a confidence/certainty value for a recommendation, show it as a small secondary label (e.g., "Based on visible indicators") rather than a numeric percentage, which would overstate false precision for an AI-only, non-diagnostic assessment |

---

## 14. Summary Sections

The Summary Page (§7.7) is built from Summary Cards (§9) grouped into these fixed categories, always in this order:

1. **Key Takeaways** — 2–4 short cards, the single most important synthesis points across all 11 feature areas.
2. **Strengths** — short cards naming what's already working well; included deliberately (not just gaps) to keep tone balanced and avoid an all-deficit reading, consistent with "calm confidence" (§2).
3. **Areas for Improvement** — short cards naming the notable gaps, phrased descriptively, not judgmentally.
4. **Next Steps / Action Items** — short, ordered list of concrete next actions, cross-referenced to the *Priority* and *Recommended* tier items from §13.

**Feature Summary vs. Overall Summary:** each feature-area page (§7.6) ends with its own one-line "in short" synthesis sentence; the Summary Page's Key Takeaways are a distinct, re-synthesized set — never a copy-paste of the 11 feature-area one-liners back to back, which would read as repetitive rather than synthesized.

---

## 15. Accessibility

- **Readable fonts:** body typeface chosen for legibility at small sizes; no ultra-light weights used for body text at any size.
- **Contrast:** all text-on-background pairs meet at least WCAG AA contrast in the on-screen report view; the PDF's palette (§4) is chosen to satisfy the same ratios so both renderings stay consistent.
- **Color blindness:** priority tiers and chart series are never distinguished by color alone — always paired with a label, icon, or pattern difference (e.g., badge text, not just badge color).
- **Large print:** the type scale (§5) has enough headroom that a "large print" export variant could scale up uniformly without breaking layout — a future extensibility consideration (§18), not a Phase 1 requirement.
- **PDF accessibility:** the PDF should be produced with a proper tagged structure (headings, reading order, alt text for images) so it is navigable by assistive technology — an implementation requirement flowing from this design's heading hierarchy (§5) and image captioning (§10).
- **Screen reader considerations:** every image requires descriptive alt text derived from its caption; every chart requires an accessible text-equivalent summary of its data (not just a visual rendering) — the underlying `analysis_content` values already exist for this per `API_SPEC.md` §8.12, so no new data is needed, only an additional textual rendering path.

---

## 16. Print Optimization

- **Margins:** the print-safe margin (§6) is enforced identically on every page, including the cover.
- **Page breaks:** breaks only occur between components, never inside one (§17).
- **Image scaling:** images scale down for print resolution limits but never scale up beyond their source resolution (§10).
- **Header repetition:** header content (§8) is identical on every interior page, so a reader flipping through a printed copy never loses orientation.
- **Footer repetition:** same as header — footer content and position never shift page to page.
- **Avoid orphan sections:** a Section Header (§9) never appears as the last line on a page with its content starting on the next page — push the whole header+first-line block to the next page instead.
- **Avoid broken cards:** no card component (§9) is ever split by a page break — see §17 for the explicit rule set.

---

## 17. PDF Design Rules

Non-negotiable rules for the rendering layer, since there is no human layout reviewer in this product's pipeline (`BRD.md` §11's no-human-review constraint applies to layout just as much as to analysis content):

1. **Never split a Recommendation Card across a page break.** If it doesn't fit in remaining space, push the whole card to the next page.
2. **Never split a chart across a page break**, including its legend/caption.
3. **Never place a heading at the bottom of a page** with its content starting on the next page — treat heading + first content block as one unbreakable unit.
4. **Keep images with their captions** — an image and its caption are one unbreakable unit.
5. **Keep Summary Cards (§14) grouped by category together** — a category (e.g., "Strengths") never splits its cards across two pages if it can instead start cleanly on a fresh page.
6. **Keep a Feature Header (§9) with at least its Metric/Score Card** — never leave a feature-area page opening with just the header and nothing else visible above the fold.
7. **Never let body text orphan/widow** — at minimum two lines of a paragraph must appear together at the top or bottom of a page, not a single stray line.
8. **Header/footer are computed independently of content flow** — a content-fitting bug must never cause the header or footer to be dropped from a page.

---

## 18. Future Extensibility

The report must accommodate future changes without a full redesign:

- **New feature areas beyond the 11 confirmed:** the Feature-Area Page template (§7.6) is deliberately generic (icon + name + metric + analysis + recommendations) so a 12th area could be added by adding data, not by inventing a new template.
- **Comparison/trend content (Phase 2):** the chart system (§11) already reserves comparison and trend chart types so that when historical or before/after data becomes part of confirmed scope, no new chart language needs to be invented.
- **Visual AI previews (Phase 2, per `BRD.md` §7):** if an "after" image type is introduced, §10's image guidance already anticipates the framing/normalization rules it would need to follow.
- **Large-print / accessible export variant:** the type scale headroom (§15) supports a future scaled variant without new components.
- **Additional languages/locales:** typographic rules (§5) avoid any layout that depends on a specific language's average word length (e.g., no fixed-width single-line headings) so translation doesn't break layout.
- **New disclaimers or legal copy:** the Alert/Flag Card and disclaimer treatment (§13) are generic enough to carry new legal copy without a new component.

Any future addition should be checked against §20's checklist before being considered "launch ready."

---

## 19. Versioning

| Version | Date | Change | Notes |
|---|---|---|---|
| 1.0 | Initial | Full design specification established | First source-of-truth version; supersedes any ad-hoc styling decisions made before this document existed |
| 1.1 | 2026-07-29 | Per-feature-area photo close-ups on all 11 Feature-Area Pages (§7.6/§10.1); header corrected to brand logo + "MyFace" wordmark + short report title, with Report ID removed from the running header and confirmed to live only on the Cover and Appendix (§8) | Client-requested change. The header correction brings the *implementation* into line with what this table already specified — see §8's note — while the per-feature image requirement is genuinely new and is documented at §7.6/§10.1. `backend/app/modules/report/pdf_generator.py`'s `TEMPLATE_VERSION` constant was bumped from `"1.0"` to `"1.1"` alongside this change, per `REPORT_TEMPLATE.md` §14 ("changes to... the feature-section template constitute a Template Version change") — the new `Image` field added to that template (§6) is exactly such a change |
| 1.2 | 2026-07-29 | Report ID removed from every visible page, including the Cover and Appendix (superseding v1.1's placement there); Cover-page logo + "MyFace" wordmark enlarged to be the page's single largest element (§3.2/§7.1) | Client-requested change. Report ID is retained only as invisible PDF `/Subject` document metadata (§8), still satisfying the Report Metadata "support/troubleshooting reference" purpose (`REPORT_TEMPLATE.md` §4) without an on-page footprint. Purely visual/branding — no Feature Section Template field changed, so `TEMPLATE_VERSION` was **not** bumped for this entry (stays `"1.1"`); see `REPORT_TEMPLATE.md` §14's distinction between this document's own version and the Template Version it tracks |

**Design governance:**

- This document is the single source of truth for the report's design. Any visual change to the rendered report (new component, new color, new page type) requires a corresponding update here **before** implementation, not after.
- The `schema_version` field already tracked in `analysis_content` (`API_SPEC.md` §8.12) should be cross-referenced with this document's version number in the Appendix's versioning footnote (§7.9), so an old, re-downloaded report can be understood against the design rules that were active when it was generated.
- Future revisions should append to the table above rather than rewriting history, so the platform can always answer "what did the report look like in version X."

---

## 20. Design Principles Checklist

Every report render — and every future addition to the report — must satisfy this checklist before being considered complete:

- [ ] Consistent branding (logo, voice, restraint) applied per §3
- [ ] Consistent spacing using the single spacing scale (§6)
- [ ] Professional typography with no more than three weights and two families (§5)
- [ ] Minimal visual clutter — no more than 6 colors on any page (§4)
- [ ] High readability — body contrast, line-height, and paragraph length all within spec (§5, §15)
- [ ] Premium appearance — white space and restraint honored, no decorative/urgency styling (§2, §3)
- [ ] Scientific credibility — every claim paired with a visual measure (§2, §11)
- [ ] Mobile-friendly source layout — the on-screen report view reflows the same grid without breaking component identity (§6)
- [ ] Print-friendly — safe margins, no split cards/charts/images, no orphans/widows (§16, §17)
- [ ] Consistent image placement, cropping, and captioning across all image types used (§10)
- [ ] Consistent charts — same color roles, legend placement, and sizing rules throughout (§11)
- [ ] Consistent recommendations — three-tier priority system applied uniformly, disclaimer micro-copy present where required (§13)
- [ ] Consistent summaries — fixed four-category structure on the Summary Page, feature one-liners distinct from the re-synthesized takeaways (§14)
- [ ] Accessibility requirements met — contrast, alt text, non-color-only signaling, tagged PDF structure (§15)
