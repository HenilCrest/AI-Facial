# REPORT_TEMPLATE.md
## AI Facial Analysis Platform — Report Content Structure Specification

**Status:** Draft for implementation — Phase 1 (MVP) scope only
**Depends on:** `BRD.md`, `PRD.md`, `PROJECT_OVERVIEW.md`, `DATABASE.md`, `API_SPEC.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, `REPORT_DESIGN_SPEC.md`
**Legend:** ✅ Confirmed by source documents · 🔵 Design recommendation (not client-specified, follows confirmed scope) · 🔴 Open question / unresolved

---

## 1. Purpose

### 1.1 Why this document exists

Every other project document answers a different question:

| Document | Question it answers |
|---|---|
| `BRD.md` | Why are we building this, and what's the business scope? |
| `PRD.md` | What must the product do, functionally? |
| `ARCHITECTURE.md` | How is the system structured technically? |
| `DATABASE.md` | How is the underlying data modeled and stored? |
| `API_SPEC.md` | How is that data exposed over HTTP? |
| `ONBOARDING_QUESTIONNAIRE_SPEC.md` | What does the platform ask the user, and how do those answers feed the analysis? |
| `REPORT_DESIGN_SPEC.md` | How does the report *look* — branding, layout, typography, color, components? |
| **`REPORT_TEMPLATE.md` (this document)** | **What does the report *contain* — which sections exist, in what order, what each one means, where its content comes from, and when it appears, expands, or disappears?** |

None of those other documents define the report's logical content structure end-to-end. `REPORT_DESIGN_SPEC.md` comes closest, but it deliberately scopes itself to *presentation* — it names page types (Cover, Disclaimer, Feature-Area pages, Summary) and the components used to render them, without defining the full business logic of what belongs in each section, why, under what conditions, or how sections relate to one another. This document fills that gap.

### 1.2 What this document owns

- The complete, ordered list of report sections and the logical (not visual) reason each one exists.
- For every section: its purpose, required vs. optional data, dependencies on other sections, business rules, display/hide conditions, expected length, and relationship to other sections.
- The standard template every one of the 11 feature-area sections must follow.
- Conditional rendering logic (when a section appears, collapses, expands, or is omitted).
- Recommendation prioritization logic (business rules — not visual treatment).
- Cross-section relationships and dependencies.
- Content hierarchy (what matters most to the reader, independent of visual weight).
- High-level writing/tone rules (pending a dedicated `REPORT_CONTENT_GUIDELINES.md`).
- Error-handling behavior at the content level (what the report *says* when data is missing — not how a broken state is styled).
- Localization content concerns (not translation infrastructure).
- Report/template versioning at the content-structure level.
- Extensibility guidance for future report content (not future UI).
- A content-completeness validation checklist.

### 1.3 What this document does NOT own

- **Visual design.** Colors, typography, spacing, grid, component visual rules, chart styling, and page layout belong exclusively to `REPORT_DESIGN_SPEC.md`. Where this document mentions a component name (e.g., "Recommendation Card"), it is referring to that component's *content contract* — what data it needs — never its visual rendering.
- **Implementation.** No React, HTML, CSS, PDF-generation, or backend code. No file formats, template engines, or rendering pipelines are discussed.
- **The `analysis_content` JSON schema.** `DATABASE.md` §5.4 and the AI Report Generation Module define the actual field-level shape of the AI-generated payload. This document defines what that payload *must logically contain* to satisfy each report section, not the JSON key names or nesting.
- **Exact disclaimer legal copy.** Per `REPORT_DESIGN_SPEC.md` §1, exact disclaimer wording is a legal/product sign-off item. This document defines *where* a disclaimer is logically required and *what it must communicate*, not its final legal text.
- **Question wording or branching logic.** That is `ONBOARDING_QUESTIONNAIRE_SPEC.md`'s domain. This document only defines how questionnaire *outputs* (answers) map onto report sections.

### 1.4 Relationship with other documents

- **`REPORT_DESIGN_SPEC.md`** — This document is content; `REPORT_DESIGN_SPEC.md` is presentation. Every page type named in `REPORT_DESIGN_SPEC.md` §7 has a corresponding content section defined here. Where the two appear to overlap (e.g., "Recommendation Card"), `REPORT_DESIGN_SPEC.md` governs *how it looks*, this document governs *what it must contain and when it appears*.
- **`BRD.md`** — BR-003 and BR-004 (the report must reflect both photo and questionnaire answers, and must cover all 11 confirmed feature areas) are the business-level mandate this document implements at the content level. The disclaimer requirement (`BRD.md` §11, no human expert review) is implemented here as a mandatory, non-conditional section (§5.2).
- **`PRD.md`** — Functional requirements around the questionnaire (23 questions, branching) and the report's feature-area coverage are treated as fixed inputs; this document does not re-derive them, only consumes them.
- **`REPORT_DATA_MAPPING.md`** (future document, not yet created) — This document defines *which section needs what kind of data, logically* (e.g., "the Skin section requires the user's skin type and acne answers"). A future `REPORT_DATA_MAPPING.md` is expected to define the literal field-by-field mapping from `analysis_content` / `measurements` / `questionnaire_responses` JSON paths into each section — the technical wiring. Until that document exists, this document's "Data Source" columns describe sources at a conceptual level (e.g., "AI-generated," "questionnaire," "CV measurement") rather than exact paths.

### 1.5 Audience

This document must be readable, without translation, by Product Managers, Designers, Developers, QA Engineers, and AI agents generating or validating report content. Anyone reading only this document should be able to answer: *"What goes in the report, why, and under what conditions?"* — without needing to read implementation code.

---

## 2. Report Goals

The report is the platform's core deliverable and its primary trust-building artifact (`BRD.md` §2, §6). Every section defined in this document must serve at least one of the following goals; a section that serves none of them should not exist.

| Goal | What it means in practice |
|---|---|
| **Educate the user** | Explain what was analyzed, how, and what the findings mean, in plain language — the user should finish the report understanding their own face better, not just holding a set of scores. |
| **Explain findings, not just state them** | Every score or observation is paired with reasoning ("why this was flagged"), never a bare number or label. |
| **Build trust in an AI-only assessment** | Because there is no human expert review (`BRD.md` §11), the report must continuously demonstrate that its content is evidence-based and personalized — not generic template text. This is why the questionnaire, the photo, and the AI analysis must all visibly inform the content (§9). |
| **Present AI observations, not diagnoses** | The report describes what is visually observable and what it may suggest — it never claims medical or diagnostic authority (§11, §5.2). |
| **Recommend improvements constructively** | Recommendations exist to help, not to manufacture dissatisfaction with the user's appearance. Tone rules (§11) and priority framing (§8) both protect this goal. |
| **Encourage professional consultation when appropriate** | Where a finding genuinely warrants it, the report flags that a licensed professional (dermatologist, orthodontist, etc.) is the appropriate next step — a defined, rare, non-diagnostic escalation path (§8, §12). |

---

## 3. Report Reading Journey

### 3.1 The journey

```
Cover
  ↓
Disclaimer
  ↓
Introduction ("Understanding Your Report")
  ↓
Overall Summary (Overall Facial Analysis + Radar Chart + Overall Score)
  ↓
Feature Sections (×11, in priority order)
  ↓
Overall Recommendations (Priority Improvements, Strengths, Areas for Improvement)
  ↓
Next Steps
  ↓
Appendix
```

### 3.2 Why this order exists

| Transition | Reasoning |
|---|---|
| **Cover → Disclaimer** | Trust and expectation-setting must happen before any finding is read. A user who reads a specific finding *before* understanding "this is AI-generated, not a diagnosis" (`BRD.md` §11) may misinterpret its authority. The disclaimer is deliberately non-skippable in the reading order (though not gated at the interaction level — see §7). |
| **Disclaimer → Introduction** | Once expectations are set, the user needs to understand *how to read* what follows — what informed the analysis (their photo + their questionnaire answers), and what the score/recommendation language means, before hitting the first live data. |
| **Introduction → Overall Summary** | The Overall Summary is deliberately positioned as the "executive summary" (`REPORT_DESIGN_SPEC.md` §7.5) — the most-read page after the cover. Users who never read past this page should still walk away with an accurate high-level picture. Presenting synthesis before detail respects how people actually read long personal reports (skim first, drill in selectively). |
| **Overall Summary → Feature Sections** | Detail follows synthesis. By the time the reader reaches feature-by-feature detail, they already have the frame (radar chart, overall score) needed to interpret each feature's standing in context. |
| **Feature Sections → Overall Recommendations** | Recommendations are deliberately *not* interleaved per-feature-only; per-feature recommendations exist (§6), but the Overall Recommendations section re-synthesizes the highest-priority items across all 11 areas into one place, so a user who wants "just tell me what to do" doesn't have to reassemble it themselves from 11 pages. |
| **Overall Recommendations → Next Steps** | Recommendations describe *what* to consider; Next Steps translates that into a concrete, ordered action list — the report's call to action. |
| **Next Steps → Appendix** | Methodology, glossary, and confidence/limitations content is reference material — valuable but not part of the primary narrative arc, so it is placed last where it doesn't interrupt the emotional/informational flow of the main report. |

---

## 4. Report Metadata

Metadata is content that describes the report itself, not the user's face. It must be present and internally consistent on every generated report. Metadata is sourced from `facial_analyses` and its related rows (`DATABASE.md` §5.4), not authored by the AI.

| Field | Purpose | Mandatory | Source (conceptual) |
|---|---|---|---|
| **Report ID** | Uniquely identifies this report instance; used for support/troubleshooting reference | Yes | `facial_analyses.id` |

**Report ID visibility (v1.2, `REPORT_DESIGN_SPEC.md` §19):** "mandatory metadata" does not require this field to be *visible on the page* — per an explicit client request, Report ID is present as the PDF's own document `/Subject` metadata (`backend/app/modules/report/pdf_generator.py`) but is never printed as on-page text anywhere, including the Cover page. This satisfies the "support/troubleshooting reference" purpose without a visible footprint. Every other row in this table remains a normal, on-page-or-otherwise-surfaced field.
| **User Name** | Personalizes the cover and running header | Yes | `users` (or questionnaire-supplied name, if `users.email`-only auth doesn't capture a display name — see `DATABASE.md` §13 Open Question 1) |
| **Generated Date** | When the analysis/report content was produced | Yes | `facial_analyses.created_at` |
| **Report Version** | The content-structure version this report was assembled against (this document's own versioning — §14) | Yes | Application config, tied to `REPORT_TEMPLATE.md` version |
| **Analysis Version** | Which AI analysis pipeline run produced this content | Yes | `facial_analyses.prompt_version` |
| **Questionnaire Version** | Which version of the 23-question flow the user completed | Yes | `questionnaire_responses` (version tag, if/when the questionnaire itself is versioned — 🔴 not yet confirmed whether `questionnaire_responses` stores a version tag) |
| **AI Model Version** | Which underlying AI model generated the content, for traceability | 🔵 Recommended, not confirmed mandatory | `facial_analyses.prompt_version` or a dedicated model-version field |
| **Language** | Content language (Phase 1 is single-language only — `BRD.md` §9 lists multi-language support as out of scope) | Yes (fixed value in Phase 1) | Application config |
| **Region** | Governs regional recommendation/disclaimer variants, if any exist (§13) | 🔵 Recommended | Application config / user locale, if captured |
| **Brand** | Which brand identity rendered this report (single-brand in Phase 1, but the field should exist for future extensibility) | Yes | Application config |
| **Logo** | Cover-page brand mark | Yes | Application config (asset reference, not content — actual rendering is `REPORT_DESIGN_SPEC.md`'s domain) |
| **Generation Timestamp** | Precise time content was generated, distinct from the user-facing "Generated Date" (which may be date-only) | Yes | `facial_analyses.created_at` / `report_files.generated_at` |

**Business rule:** metadata must never be inferred or defaulted silently. If a field is unavailable (e.g., no display name captured), the section render falls back to a defined neutral value (e.g., "Your Report") rather than displaying an empty or malformed field — see §12.

---

## 5. Complete Report Structure

Each section below follows the same content contract: **Purpose · Required Data · Optional Data · Dependencies · Business Rules · Display Conditions · Expected Length · Required Components · Relationship with other sections.**

"Required Components" references component *names* from `REPORT_DESIGN_SPEC.md` §9 purely to identify which content contract applies — this document does not redefine those components' visual behavior.

### 5.1 Cover Page

| Aspect | Definition |
|---|---|
| **Purpose** | First impression; establishes that this is a personalized, premium deliverable — not a generic template dump. |
| **Required Data** | Report Metadata (§4): user name, generated date, brand/logo. |
| **Optional Data** | None. |
| **Dependencies** | None — this is the entry point. |
| **Business Rules** | Must not reveal any finding, score, or recommendation. Its only job is identity and trust framing. |
| **Display Conditions** | Always present; never conditional. |
| **Expected Length** | One page equivalent. |
| **Required Components** | Section Header (title treatment). |
| **Relationship with other sections** | Precedes everything; referenced by nothing. |

### 5.2 Disclaimer

| Aspect | Definition |
|---|---|
| **Purpose** | Sets the legal and expectational frame: this is an AI-generated, non-diagnostic assessment with no human expert review (`BRD.md` §11). |
| **Required Data** | Standing disclaimer body copy (legal/product-owned text, not AI-generated), confidentiality note. |
| **Optional Data** | Region-specific disclaimer variant, if regional legal requirements differ (§13). |
| **Dependencies** | None. |
| **Business Rules** | This section's content is **never** AI-generated — it is fixed, legally-reviewed copy inserted by the application, identical for every report of a given region/version. It must never be silently omitted, shortened, or paraphrased per-report. |
| **Display Conditions** | Always present; never conditional; never collapsible. |
| **Expected Length** | Short — a single page equivalent, deliberately restrained (`REPORT_DESIGN_SPEC.md` §7.2). |
| **Required Components** | (Content-only; no chart/metric components apply here.) |
| **Relationship with other sections** | Its "no diagnosis" framing governs how every subsequent section's language must read (§11) and is specifically re-invoked inline wherever a Priority-tier recommendation or Alert/Flag Card appears (§8). |

### 5.3 Introduction ("Understanding Your Report")

| Aspect | Definition |
|---|---|
| **Purpose** | Teaches the reader how to interpret what follows: what informed the analysis, and what recurring concepts (score, confidence, priority tier) mean. |
| **Required Data** | Short synthesized statement of inputs used ("your photo and your responses about X, Y, Z" — a synthesis, never a raw question dump per `REPORT_DESIGN_SPEC.md` §7.3), a plain-language explanation of the scoring/priority/confidence vocabulary used throughout the report. |
| **Optional Data** | None. |
| **Dependencies** | Questionnaire completion (its synthesized summary references questionnaire themes, not verbatim answers). |
| **Business Rules** | Must not repeat individual questionnaire answers verbatim; must synthesize (e.g., "we factored in your goals around skin clarity and definition" rather than listing raw question IDs/answers). |
| **Display Conditions** | Always present. |
| **Expected Length** | Short — a few short paragraphs plus a compact "inputs considered" info card. |
| **Required Components** | Information Card. |
| **Relationship with other sections** | Establishes vocabulary (score, confidence, priority) reused without re-explanation in every Feature Section (§6) and the Overall Recommendations section (§5.11). |

### 5.4 Overall Summary

This is a composite section made of three sub-parts that always appear together.

#### 5.4.1 Overall Facial Analysis (synthesis statement)

| Aspect | Definition |
|---|---|
| **Purpose** | A short, AI-generated narrative synthesizing the whole face — the "executive summary" sentence(s) a user reads if they read nothing else. |
| **Required Data** | AI-generated synthesis text drawing on all 11 feature areas' findings. |
| **Optional Data** | None. |
| **Dependencies** | Requires all 11 feature analyses to be complete (see §12 for behavior if some are missing/low-confidence). |
| **Business Rules** | Must reference the whole face holistically — must not simply concatenate 11 feature one-liners (this exact anti-pattern is explicitly called out in `REPORT_DESIGN_SPEC.md` §14 for the closing Summary Page, and applies equally here). |
| **Display Conditions** | Always present once analysis is complete. |
| **Expected Length** | 2–4 sentences. |
| **Required Components** | Analysis Card. |
| **Relationship with other sections** | Feeds from, and must stay consistent with, every Feature Section (§6); its tone sets the register for the whole report. |

#### 5.4.2 Radar Chart (cross-feature overview)

| Aspect | Definition |
|---|---|
| **Purpose** | At-a-glance visual standing across all 11 feature areas, before the reader commits to reading feature-by-feature. |
| **Required Data** | One numeric/graded score per feature area (11 data points). |
| **Optional Data** | A benchmark/reference band — 🔴 not in confirmed Phase 1 scope (`REPORT_DESIGN_SPEC.md` §11 explicitly reserves this for later). |
| **Dependencies** | Requires each Feature Section's Overall Score (§6) to exist. |
| **Business Rules** | Axis labels use full feature-area names, never abbreviations (`REPORT_DESIGN_SPEC.md` §11). Every plotted value must map to real `analysis_content` data — never a placeholder/decorative value. |
| **Display Conditions** | Requires at least a usable score for each of the 11 areas; see §12 for partial-data fallback. |
| **Expected Length** | One chart plus a short caption. |
| **Required Components** | Score/Chart Component. |
| **Relationship with other sections** | Visual index into the 11 Feature Sections; a reader should be able to identify "which areas need my attention" from this chart alone before reading further. |

#### 5.4.3 Overall Score

| Aspect | Definition |
|---|---|
| **Purpose** | A single top-line number/grade some users will fixate on — deliberately paired with qualitative framing so it is never read as a bare, context-free number (`REPORT_DESIGN_SPEC.md` §9, Metric/Score Card rules). |
| **Required Data** | One overall numeric or graded value, one short qualitative label. |
| **Optional Data** | None. |
| **Dependencies** | Derived from the 11 feature scores (aggregation logic owned by the AI/analysis pipeline, not this document). |
| **Business Rules** | Never presented as a percentage implying diagnostic precision (mirrors the confidence-indicator rule in `REPORT_DESIGN_SPEC.md` §13); always paired with a one-word/short qualitative descriptor. |
| **Display Conditions** | Always present alongside the Radar Chart. |
| **Expected Length** | One Metric/Score Card. |
| **Required Components** | Metric / Score Card. |
| **Relationship with other sections** | Summarizes the same 11 scores the Radar Chart visualizes — the two must never disagree. |

### 5.5–5.15 Feature Sections (×11)

Hair, Brows/Eyebrows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears.

All 11 feature sections share one identical content template, defined in full in §6, rather than being separately specified 11 times here (this is itself a business rule: structural consistency across all 11 areas is mandatory — `REPORT_DESIGN_SPEC.md` §7.6 states the same rule for layout, and it applies equally to content shape). Two properties are common to all 11 and stated once here:

| Aspect | Definition |
|---|---|
| **Business Rules (shared)** | All 11 areas are **always analyzed and always present** — the questionnaire personalizes *depth and emphasis*, never *which areas exist* (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §1, architectural constraint; `BRD.md` BR-004). No feature section may be entirely omitted because the user expressed no concern about it. |
| **Display Conditions (shared)** | Always rendered; ordering is determined by the Priority Rules in §8, not alphabetically and not by a fixed default order. |

### 5.16 Overall Recommendations

| Aspect | Definition |
|---|---|
| **Purpose** | Re-surfaces the highest-priority actionable items across all 11 feature sections in one place, so the reader isn't required to reassemble a to-do list themselves. |
| **Required Data** | The *Priority*-tier and *Recommended*-tier items pulled from each Feature Section's Recommendations (§6). |
| **Optional Data** | *Consider*-tier items may be included at lower visual/structural prominence, or omitted from this rollup entirely if too numerous — 🔵 recommend showing only Priority + Recommended tiers here, per `REPORT_DESIGN_SPEC.md` §13's "Summary Page re-surfaces only the highest-tier items." |
| **Dependencies** | Requires all 11 Feature Sections' recommendation content to exist. |
| **Business Rules** | Grouped by priority tier, not by feature area (mirrors `REPORT_DESIGN_SPEC.md` §13's grouping rule); never a copy-paste of feature-level one-liners — this is a re-synthesized set (§14 of `REPORT_DESIGN_SPEC.md`). |
| **Display Conditions** | Always present; if zero Priority/Recommended-tier items exist across all 11 areas (an all-Consider-tier report), this section still appears but leads with the Strengths sub-section instead of an empty priority list — see §12. |
| **Expected Length** | Composite of four Summary Card groupings (§5.16.1–5.16.4). |
| **Required Components** | Recommendation Card, Summary Card. |
| **Relationship with other sections** | Directly derived from §6's per-feature Recommendations; must never introduce a recommendation not traceable to a specific feature section. |

This section itself is composed of four fixed sub-groupings, always in this order (`REPORT_DESIGN_SPEC.md` §14):

1. **Key Takeaways** — 2–4 cards, the most important synthesis points across all 11 areas.
2. **Strengths** — cards naming what's already working well. Mandatory, not optional, even in a report with many flagged concerns — deliberately keeps the tone balanced (§2, §11).
3. **Areas for Improvement** — cards naming notable gaps, phrased descriptively, never judgmentally (§11).
4. **Priority Improvements / Next Steps input** — the *Priority*-tier items that feed directly into §5.17.

### 5.17 Next Steps

| Aspect | Definition |
|---|---|
| **Purpose** | Converts the Overall Recommendations into a concrete, ordered action list — the report's explicit call to action. |
| **Required Data** | An ordered list of concrete next actions, cross-referenced to the Priority and Recommended tier items (`REPORT_DESIGN_SPEC.md` §14). |
| **Optional Data** | A professional-consultation flag/callout, only where a genuine Priority-tier, professional-follow-up-flagged item exists (§8, §12). |
| **Dependencies** | Requires §5.16 (Overall Recommendations) to exist. |
| **Business Rules** | Every item must trace back to a specific recommendation already shown earlier in the report — this section never introduces new findings. |
| **Display Conditions** | Always present. |
| **Expected Length** | Short, scannable ordered list. |
| **Required Components** | Summary Card. |
| **Relationship with other sections** | Terminal synthesis of §5.16; the last content-bearing section before the Appendix. |

### 5.18 Appendix

| Aspect | Definition |
|---|---|
| **Purpose** | Reference material that supports but doesn't drive the primary narrative: methodology notes, glossary of terms, confidence/limitations explanation. |
| **Required Data** | A glossary of report terminology (score, confidence, priority tier, feature area), a plain-language methodology note (what kind of analysis was performed, at a conceptual level — never implementation detail). |
| **Optional Data** | A structured summary of questionnaire inputs considered (distinct from, and more detailed than, the Introduction's synthesized version), a data-limitations note. |
| **Dependencies** | None — self-contained reference content. |
| **Business Rules** | Never introduces new findings or recommendations; purely explanatory/reference. |
| **Display Conditions** | Always present. |
| **Expected Length** | Longest reference section, but low information-density per page (tables, glossary, per `REPORT_DESIGN_SPEC.md` §12). |
| **Required Components** | Callout, Tag. |
| **Relationship with other sections** | Supports every prior section by defining the vocabulary they use; introduced last so it never interrupts the main reading arc (§3). |

---

## 6. Feature Section Template

Every one of the 11 feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears) must be assembled from the following identical template. This uniformity is a deliberate business rule (§5.5–5.15), not a convenience — it lets the reader develop pattern-recognition after the first feature area and lets QA validate all 11 against one contract.

| Field | Purpose | Required / Optional | Business Rules |
|---|---|---|---|
| **Header** | Names the feature area; carries a priority badge if this area was flagged by the questionnaire or scoring as needing elevated attention (§8) | Required | Must use the full feature-area name, consistent with Radar Chart axis labels (§5.4.2) |
| **Image** *(added v1.1)* | A close-up crop of this specific facial region from the user's own uploaded photo — never a stock or generic image | Optional — present only when landmark detection can be re-run successfully against the original photo (`REPORT_DATA_MAPPING.md` §5) | Always derived from the user's own photo (`ARCHITECTURE.md` §9's sensitive-data posture); approximate framing for the seven areas without dedicated facial landmarks (Hair, Ears, Neck, Cheeks, Jaw, Chin, Skin) — a documented heuristic, not a validated segmentation (`REPORT_DESIGN_SPEC.md` §10.1); never blocks the rest of the section from rendering if unavailable |
| **Overall Score** | Single headline metric for this feature area | Required | Same numeric/graded convention used in the Radar Chart and Overall Score (§5.4) — scales must be consistent across all 11 areas so cross-comparison is meaningful |
| **Measurements** | Where a CV-derived measurement exists (e.g., a symmetry or proportion metric from `facial_analyses.measurements`), it is surfaced here as supporting evidence | Optional — only present where the CV pipeline produced a relevant measurement for this area | Never presented as a diagnostic/clinical value; always framed as a descriptive measurement |
| **Observations** | The AI-generated narrative describing what was visually observed for this feature | Required | Must be evidence-first (`REPORT_DESIGN_SPEC.md` §2) — describes what is observed, not merely what is concluded |
| **Strengths** | What's already working well for this specific feature area | Required (may be brief) | Never omitted even in a heavily-flagged area — keeps tone balanced (§11) at the per-feature level, mirroring the report-level rule in §5.16 |
| **Weaknesses / Areas of Note** | Notable gaps or concerns identified for this feature area | Optional — present only where genuinely identified; a feature with no notable concerns does not need to manufacture one | Phrased descriptively, never judgmentally (§11) |
| **Recommendations** | Actionable suggestion(s) tied to this feature's findings | Optional — present only where a genuine recommendation applies | Each recommendation carries a priority tier (Consider / Recommended / Priority — §8); ordered highest-priority-first within the section (`REPORT_DESIGN_SPEC.md` §13) |
| **Confidence** | A qualitative confidence indicator for this feature's findings, where the AI pipeline exposes one | Optional — depends on pipeline output availability | Shown as a qualitative label (e.g., "Based on visible indicators"), never a numeric percentage (`REPORT_DESIGN_SPEC.md` §13) — protects against implying false diagnostic precision |
| **Summary** | A one-line "in short" synthesis sentence closing out the feature area | Required | Must be distinct from (not a fragment reused in) the Overall Summary's synthesis — the Overall Summary re-synthesizes across all 11, it does not concatenate these one-liners (§5.4.1) |

**Required Fields (must always be present, even if brief):** Header, Overall Score, Observations, Strengths, Summary.
**Optional Fields (present only when the underlying data supports them):** Image, Measurements, Weaknesses, Recommendations, Confidence.

**Source note for Observations/Strengths/Weaknesses/Recommendations/Confidence (v1.3, Gemini removed 2026-07-30):** these fields can now come from either of two sources, depending on the PDF render only — the persisted Phase 8 output (`analysis_content`, always the `summary` field; other fields only when Phase 8's own schema happens to produce them) or, when configured, the optional self-hosted content-enrichment layer (`REPORT_DATA_MAPPING.md` §3.7) expanding that same `summary` into the fuller set. This distinction is invisible to this template's contract — a feature section looks and behaves identically either way, and the on-screen report / raw API response are unaffected regardless (they always read the persisted, un-enriched content).

---

## 7. Conditional Rendering Rules

This section governs when content **appears, disappears, expands, collapses, or moves**, as distinct from §12 (which governs behavior under genuinely missing/failed data).

| Condition | Effect |
|---|---|
| No concern flagged for a given feature area's optional sub-fields (e.g., no skin issue reported) | The Weaknesses and/or Recommendations sub-fields for that feature collapse/omit; the feature section itself is never removed (§5.5–5.15's shared rule) — only its optional depth shrinks |
| Low AI confidence for a specific feature's finding | A confidence qualifier is shown (§6); the finding itself is still presented, softened in language, never silently hidden — hiding a low-confidence finding would be less transparent than flagging it |
| No relevant questionnaire answer feeding a given feature | Recommendation depth for that feature is reduced (fewer, more generic-but-still-evidence-based suggestions) rather than fabricating personalization the pipeline doesn't have grounds for |
| A feature area has zero flagged concerns and zero elevated questionnaire emphasis | Section still renders in full per the mandatory template (§6); it simply reads as a short, mostly-positive section — brevity, not omission |
| A user selects a top-3 concern area in the questionnaire (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §Section 3) | That feature area's priority badge is elevated and its position in the reading order moves earlier (§8) — content depth may also expand slightly to address the stated concern directly |
| A genuinely flagged, professional-follow-up-worthy finding exists | An Alert/Flag Card appears within that feature section (rare, reserved use per `REPORT_DESIGN_SPEC.md` §9) and the corresponding item is surfaced again in Next Steps (§5.17) |

---

## 8. Report Priority Rules

### 8.1 Priority tiers

Recommendations use exactly three tiers, matching `REPORT_DESIGN_SPEC.md` §13 — this document defines the *business logic* behind tier assignment; visual treatment (badge color, border weight) is `REPORT_DESIGN_SPEC.md`'s domain.

| Tier | Meaning | When assigned |
|---|---|---|
| **Priority** | The finding is significant enough, and confident enough, that the report explicitly encourages professional follow-up alongside the recommendation | Reserved, rare use — only where the AI pipeline's finding meets a defined significance + confidence threshold (threshold definition owned by the AI/analysis pipeline, not this document) |
| **Recommended** | A genuine, evidence-backed suggestion worth acting on, without professional-escalation framing | The default tier for any concrete, specific recommendation tied to an observed finding |
| **Consider** | A lower-stakes, optional suggestion — often lifestyle-oriented or preventative | Used for general-wellness suggestions not tied to a specific flagged concern (e.g., a sunscreen reminder surfaced from lifestyle questionnaire answers even absent a specific skin finding) |

An implicit informational tier also exists for content that carries no actionability at all (e.g., a Strengths card) — these are not "recommendations" and are not tiered; they are handled as their own content type (§6, §5.16).

### 8.2 Ordering logic

- **Within a feature section:** recommendations are ordered highest-priority-first (Priority → Recommended → Consider).
- **Across the whole report:** the Overall Recommendations section (§5.16) re-surfaces only Priority and Recommended tier items, grouped by tier (not by feature area) — a reader scanning only that section sees "what matters most," not "everything, organized by body part."
- **Feature section reading order itself** (which of the 11 areas appears first) is driven by:
  1. Any area explicitly selected as a top-3 concern in the questionnaire (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §Section 3) is elevated earlier in the order.
  2. Among remaining areas, ordering follows the severity/priority of their own findings (an area with a Priority-tier recommendation is not buried after several Consider-only areas).
  3. Where no distinguishing signal exists, a stable default order (🔵 recommended: Skin, Hair, Eyes, Brows, Nose, Cheeks, Jaw, Chin, Lips, Neck, Ears — reflecting general visual prominence) applies for consistency across reports.

---

## 9. Cross-Section Relationships

The report is not 11 independent write-ups stapled together — features interact, and the content must reflect that.

| Relationship | Why it matters |
|---|---|
| **Jaw affects the profile/overall summary** | Jaw definition materially shapes how the AI's holistic Overall Summary (§5.4.1) characterizes facial structure; the Jaw section's findings must be consistent with, not contradicted by, the Overall Summary's framing. |
| **Skin affects overall appearance framing** | Skin (the highest-variance, highest-personalization feature per `ONBOARDING_QUESTIONNAIRE_SPEC.md` §2) often colors the general tone of the Overall Summary; if Skin carries a Priority-tier finding, the Overall Summary should acknowledge it rather than reading inconsistently upbeat. |
| **Hair affects facial framing** | Hair (including hairline and facial hair) frames how other features — especially Jaw and Chin — are visually interpreted; the questionnaire's `q_facial_hair` answer directly informs both the Hair section and the Jaw/Chin sections' Observations, since visible beard coverage changes what a jaw/chin measurement can and can't confidently claim (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §Section 5). |
| **Questionnaire answers affect recommendation priority, not existence** | Per the architectural constraint reiterated throughout this document, questionnaire answers change *emphasis and tier*, never *whether a feature section exists* (§5.5–5.15). |
| **The Overall Summary references every feature section** | §5.4.1's synthesis text must draw on all 11 areas — it is invalid for the Overall Summary to be generated from only a subset of feature findings, since that would misrepresent the analysis's completeness. |
| **The Radar Chart and Overall Score must never disagree with the 11 individual Feature Section scores** | Both are derived views of the same 11 underlying scores (§5.4.2, §5.4.3); any aggregation logic that could produce an inconsistent headline number relative to the detail pages is a data-integrity bug, not a content-design choice. |

---

## 10. Content Hierarchy

What the reader should notice first is not the same question as what looks visually largest (that's `REPORT_DESIGN_SPEC.md`'s domain) — this section defines *informational* priority.

| Tier | Content | Reasoning |
|---|---|---|
| **Most Important** | Overall Summary synthesis (§5.4.1), Overall Score (§5.4.3), Radar Chart (§5.4.2), any Priority-tier recommendation | These are what a reader who reads only one page should retain. |
| **Important** | Each Feature Section's Overall Score and Observations (§6), Overall Recommendations' Key Takeaways (§5.16.1) | The primary substance of the report — most readers engage with this level. |
| **Supporting** | Feature Section Measurements, Confidence indicators, Strengths/Weaknesses detail, Next Steps ordering | Reinforces and adds credibility/actionability to the Important tier, but is not, on its own, the reader's main takeaway. |
| **Reference** | Appendix glossary and methodology, full metadata block, disclaimer legal text | Necessary for completeness, transparency, and trust, but not part of the primary narrative the reader is expected to retain. |

---

## 11. Writing Rules

A dedicated `REPORT_CONTENT_GUIDELINES.md` does not yet exist. Until it does, this section defines high-level rules that all AI-generated report copy must follow; the future guidelines document should expand, not contradict, these.

- **Objective** — describe what is observed, not what the AI "believes" or "feels."
- **Professional** — register consistent with a considered assessment, not a casual chat.
- **Non-judgmental** — a finding is described, never framed as a flaw to feel bad about (`REPORT_DESIGN_SPEC.md` §2's "calm confidence" principle applies equally to content, not just visuals).
- **Evidence-based** — every claim traces to a photo-derived observation or a questionnaire answer; the AI must not invent detail with no grounding.
- **Actionable** — recommendations, where present, are concrete enough to act on, not vague platitudes.
- **Clear** — plain language over technical/clinical jargon; where a technical term is necessary, the Appendix glossary (§5.18) defines it.
- **Supportive** — the Strengths content (§5.16, §6) is not an afterthought; balance is a structural requirement, not a tone suggestion.
- **Never exaggerate** — findings are stated at the confidence level the pipeline actually supports (§6's Confidence field), never inflated for dramatic effect.
- **Never diagnose** — the report describes visual observations and general suggestions; it never states or implies a medical diagnosis (§5.2, §12).
- **Never shame** — no content may frame a finding as something to be embarrassed about; this is a hard rule, not a style preference, given the emotionally personal nature of the subject matter (`REPORT_DESIGN_SPEC.md` §2).

---

## 12. Error Handling

The report must remain readable and trustworthy even when upstream data is incomplete. This section defines *content-level* fallback behavior; technical retry/error logic belongs to `ARCHITECTURE.md` and `API_SPEC.md`.

| Scenario | Content-level behavior |
|---|---|
| **Image missing or failed validation** | The analysis pipeline should not reach report-generation in this state at all (`API_SPEC.md` §8.7's `failed` status is surfaced pre-report, at the analysis-polling stage) — this document assumes a report is only ever generated for a `completed` analysis. If this document is ever asked to render a partial state, no feature section may claim a finding it cannot support; the report should not be generated until the analysis has genuinely completed. |
| **Analysis incomplete for one or more feature areas** | The Overall Summary (§5.4.1) and Radar Chart (§5.4.2) note that a full picture is not yet available for the affected area(s) rather than silently omitting them from the chart or fabricating a placeholder score. |
| **Landmarks missing (CV measurement unavailable for a feature)** | That feature's Measurements sub-field (§6) is omitted; the Observations sub-field (AI-generated, not CV-dependent) still renders if the pipeline can support it from the photo generally. |
| **Model confidence low for a specific finding** | The Confidence field (§6) surfaces a qualifying note (e.g., "based on visible indicators, lower certainty") rather than suppressing the finding — transparency about uncertainty is preferred to silent omission, consistent with the "never exaggerate" writing rule (§11). |
| **Questionnaire incomplete** | Per `PRD.md`, the questionnaire must be completed before photo upload/analysis begins — so a fully missing questionnaire should not reach report-generation. If specific optional/branching answers were skipped by design (not incompleteness), the relevant feature sections simply use reduced recommendation depth (§7), not an error state. |
| **Some metrics unavailable** | The Overall Score (§5.4.3) and Radar Chart (§5.4.2) are computed from whatever complete feature scores exist; a section with a genuinely unavailable score is flagged as such in the chart rather than plotted as zero (zero would misrepresent "no data" as "worst possible finding"). |

**Governing principle:** the report should never look "broken" — every fallback above degrades gracefully into still-readable, honestly-labeled content, never a blank section, a placeholder Lorem-ipsum-style value, or a silently fabricated finding.

---

## 13. Localization

Phase 1 is explicitly single-language and single-market (`BRD.md` §9: "Multi-language support... " is out of scope). This section defines the content-level hooks that should exist now so future localization doesn't require a structural rewrite.

| Aspect | Phase 1 behavior | Future extensibility note |
|---|---|---|
| **Units** | A single measurement convention (metric or imperial, per `REPORT_DESIGN_SPEC.md`/application default — 🔴 not explicitly confirmed by source docs) used consistently across all Measurements fields (§6) | Should be parameterized per report locale, not hardcoded into AI-generated text |
| **Language** | Single language, matching the Report Metadata `Language` field (§4) | The `Language` metadata field already exists precisely so a future multi-language version doesn't require adding a new field — only new content variants |
| **Date Format** | Single, consistent format across Report Metadata and any dated content | Should follow the `Region` metadata field once regional variants exist |
| **Regional Recommendations** | Not currently varied by region — recommendation content is the same regardless of user location | Future: some recommendation types (e.g., professional-consultation framing) may need region-specific phrasing to match local healthcare/cosmetic-practice norms |
| **Medical Disclaimer Differences** | A single standing disclaimer (§5.2) | Future: some regions may have distinct required legal disclaimer language; the Disclaimer section's "region-specific variant" optional field (§5.2) already anticipates this |
| **Future Translation Support** | Not applicable in Phase 1 | This document's section structure (headers, business rules, tone) should translate as a unit — no section should assume idiomatic phrasing that doesn't translate cleanly, per the "Clear" writing rule (§11) |

---

## 14. Report Versioning

| Concept | Definition |
|---|---|
| **Template Version** | This document's own version — the content-structure contract a given report was assembled against. Tracked in Report Metadata (§4) as "Report Version." Changes to section order, mandatory/optional status, or the feature-section template (§6) constitute a Template Version change. |
| **Schema Version** | Distinct from Template Version — refers to the shape of the underlying `analysis_content` JSON (`DATABASE.md` §5.4's `schema_version` column). A Template Version change does not necessarily require a Schema Version change, and vice versa; they are tracked independently because content *structure* (this document) and content *payload shape* (the AI module's schema) can evolve at different rates. |
| **Backward Compatibility** | `DATABASE.md` §13 Open Question 4 notes that no confirmed policy yet exists for whether older-schema reports are migrated forward or rendered as-is indefinitely. This document takes no position beyond flagging that any future Template Version change must explicitly state whether it applies retroactively to already-generated reports or only to newly-generated ones — silence on this point is not acceptable for any future revision of this document. |
| **Future Extensions** | New sections (§15) should be additive to this document's structure — appended as new numbered sections with the same content contract (Purpose/Required Data/etc.) — rather than requiring renumbering or restructuring of existing sections, to keep historical reports' Template Version references meaningful. |

**Template Version 1.0 → 1.1 (2026-07-29):** added the optional `Image` field to the Feature Section Template (§6) and corrected the running header's branding (`REPORT_DESIGN_SPEC.md` §19 v1.1 entry). **Not retroactive:** an already-`generated` `report_files` row (`DATABASE.md` §5.6) is never rewritten in place — it keeps whatever `template_version` it was actually rendered with, and remains a valid, unchanged artifact. Only a *newly triggered* generation (a first-time render, or a fresh retry of a `failed`/absent one, per `ARCHITECTURE.md` §10's "PDF generation is retryable on demand") produces a `1.1`-template PDF. A user who already downloaded a `1.0` report and later re-downloads without anything having invalidated the stored file will keep receiving that same `1.0` artifact, not a silently upgraded one — consistent with `report_files`' whole design as an independently-retryable, per-render artifact rather than a live view.

---

## 15. Future Extensibility

The following are explicitly out of Phase 1 scope (`BRD.md` §9) but are named here so the current structure doesn't foreclose them. None of the below are designed in this revision — only the extension point is identified.

| Future capability | How this document's structure accommodates it |
|---|---|
| **Additional facial features** | The Feature Section Template (§6) is designed to be area-agnostic; a 12th area would slot into §5.5–5.15's list and §8.2's ordering logic without changing the template contract. |
| **Historical reports** | Report Metadata (§4) already carries a Generated Date and Report ID per report; a user with multiple reports over time is a dashboard/comparison concern (`ARCHITECTURE.md` §4.9), not a change to a single report's content structure. |
| **Progress tracking / Before-After comparisons** | Would introduce a new section type (a comparison view referencing two Report IDs) — additive per §14, not a restructuring of the existing single-report sections. |
| **AI-generated simulations** (hairstyle, outfit, aging previews — `BRD.md` §9 deferred items) | These are visual, generated-media features; if ever added to the report itself, they would appear as new optional sub-fields within relevant Feature Sections (e.g., a Hair section could gain an optional "style preview" field) rather than requiring a new document. |
| **Video analysis** | Would primarily affect the AI/CV pipeline and `measurements` schema; at the content-structure level, it likely surfaces as enriched Measurements (§6) rather than new sections. |
| **Multiple image analysis** | Similarly a pipeline-level input change; report content structure (§5, §6) is designed around one synthesized set of findings per feature area, regardless of how many source images fed it. |
| **Medical integrations** | Would likely introduce a new, clearly-labeled "Professional Referral" section distinct from the existing Priority-tier recommendation flag (§8) — the two must not be conflated, since a referral to a specific integrated provider is a materially different (and more legally sensitive) claim than the current general "consider professional consultation" framing (§12, §11's "never diagnose" rule). |

---

## 16. Report Validation Checklist

A generated report should satisfy every item below before being considered complete and deliverable.

- [ ] All 11 feature sections are present (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears) — none omitted regardless of questionnaire answers (§5.5–5.15).
- [ ] Every feature section includes all five required fields: Header, Overall Score, Observations, Strengths, Summary (§6).
- [ ] Feature section ordering reflects the Priority Rules (§8.2) — not a fixed alphabetical default.
- [ ] Every recommendation carries exactly one priority tier: Consider, Recommended, or Priority (§8.1) — never a fourth ad-hoc tier.
- [ ] The Overall Summary (§5.4.1) references findings from all 11 feature areas, and is a true synthesis, not a concatenation of feature one-liners.
- [ ] The Radar Chart (§5.4.2) and Overall Score (§5.4.3) are numerically consistent with the 11 individual feature scores.
- [ ] Report Metadata (§4) is complete: Report ID, User Name, Generated Date, Report Version, Analysis Version, Questionnaire Version, Language, Brand, Logo, Generation Timestamp all present.
- [ ] Confidence is shown wherever the pipeline exposes it, as a qualitative label — never a numeric percentage (§6, §11).
- [ ] No section is empty/blank where the template (§6) marks a field required — required fields degrade to brief content, never to nothing (§7, §12).
- [ ] The Disclaimer (§5.2) is present, unmodified from its standing legal copy, and not silently omitted or shortened.
- [ ] No feature section's content contradicts the Overall Summary or another feature section's findings (§9).
- [ ] The Overall Recommendations section (§5.16) contains all four sub-groupings in the fixed order: Key Takeaways, Strengths, Areas for Improvement, Priority Improvements — and is a re-synthesis, not a copy-paste of per-feature content.
- [ ] Next Steps (§5.17) items are all traceable to a recommendation already shown earlier in the report — no new findings introduced at this stage.
- [ ] Business rules from §11 (writing rules) are satisfied: no diagnosis language, no shaming language, no unsupported exaggeration anywhere in AI-generated copy.
- [ ] Any Priority-tier recommendation or Alert/Flag Card is paired with the short inline disclaimer reminder (§5.2, §8).
- [ ] Appendix (§5.18) glossary covers every specialized term used elsewhere in the report (score, confidence, priority tier, feature area names).
- [ ] Where a feature-area Image (§6, v1.1) is present, it is a crop of the user's own photo, never a placeholder or stock image, and its caption is descriptive-only.
- [ ] The running header shows the brand logo + wordmark and a short report title only — never the Report ID (§4/§8).
- [ ] Report ID does not appear as visible text on any page, including the Cover — it is present only as PDF `/Subject` metadata (§4 v1.2 note).
- [ ] The Cover page's logo + "MyFace" wordmark are sized as the single largest brand element on the page (§4 v1.2 note, `REPORT_DESIGN_SPEC.md` §3.2/§7.1).

---

*This document defines the AI Facial Analysis Report's logical content structure and is the single source of truth for what the report contains, why, and under what conditions. It is implementation-independent by design: it does not specify visual design (`REPORT_DESIGN_SPEC.md`), the `analysis_content` JSON schema (`DATABASE.md`, AI Report Generation Module), or exact field-level data mapping (future `REPORT_DATA_MAPPING.md`). It should be revisited whenever the questionnaire structure, confirmed feature-area list, or Phase scope changes, and is intended to remain stable and referenceable by Product, Design, Engineering, QA, and AI agents for the life of the report artifact.*
