# PHASE2_REPORT_TEMPLATE.md
### AI Facial Analysis Platform — Phase 2 Enriched Report Content / Template Specification

**Status:** Content/narrative-structure specification — documentation only, not an implementation artifact
**Legend:** ✅ Confirmed (from upstream documents) · 🔵 Proposed (content recommendation, not stakeholder-confirmed) · 🔴 TBD / open decision

---

## 0. Document Purpose and Authority

This document defines **what content belongs in each section of the Phase 2 enriched facial-analysis report, and what rules the report-generation layer (the LLM narrative layer) must follow when producing that content.** It answers *"what should the Phase 2 report say, and under what constraints?"* — it does not define what the report looks like (`PHASE2_REPORT_DESIGN_SPEC.md`), where each displayed value comes from field-by-field (`PHASE2_REPORT_DATA_MAPPING.md`, not yet created), how scores are computed (`PHASE2_SCORING_SPEC.md`), or the external API contract (`PHASE2_API_SPEC.md`).

**Authority order consulted (highest first):**

1. `PHASE2_REQUIREMENTS_ANALYSIS.md` — finalized Phase 2 requirements baseline
2. `PHASE2_BRD.md`
3. `PHASE2_PRD.md`
4. `PHASE2_SCORING_SPEC.md`
5. `PHASE2_ARCHITECTURE.md`
6. `PHASE2_DATABASE.md`
7. `PHASE2_API_SPEC.md`
8. `PHASE2_REPORT_DESIGN_SPEC.md`

**Phase 1 documents consulted for content continuity:** `REPORT_TEMPLATE.md` (the Phase 1 content-structure baseline this document extends), `REPORT_DESIGN_SPEC.md`, `REPORT_DATA_MAPPING.md`, `PROJECT_OVERVIEW.md`, `CLAUDE.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`.

`PHASE2_REPORT_DESIGN_SPEC.md` is the authoritative source for Phase 2 report structure and presentation; its section order and information architecture govern this document's section list (§4). `REPORT_TEMPLATE.md` is the Phase 1 baseline for content/template style and is extended, not replaced, throughout. `PHASE2_VISION_REFERENCE.md` and any external benchmark report are non-authoritative and are not used as a source of requirements here, consistent with the posture already established in `PHASE2_REPORT_DESIGN_SPEC.md` §0.

**This document does not:** modify application code, implement report generation, implement PDF generation, implement frontend components, modify any database/API/architecture/scoring document, modify any Phase 1 report document, modify `PHASE2_REPORT_DESIGN_SPEC.md`, create `PHASE2_REPORT_DATA_MAPPING.md`, invent new product requirements, invent scoring formulas, invent CV measurements, invent API fields, invent database fields, invent AI-image-generation behavior, or resolve existing 🔴 product decisions without authoritative support. It produces exactly one artifact: `docs/report/PHASE2_REPORT_TEMPLATE.md`.

---

## 1. Source Document Review Summary

Every content rule below is traceable to one of the eight documents in §0's authority order, or to a Phase 1 `REPORT_TEMPLATE.md` content rule being carried forward. Where a content question has no upstream answer, it is marked 🔴 and routed to §30 rather than resolved by invention.

Three upstream gaps materially shape this document and are carried forward, not resolved here:

- **Exact label/badge copy** (e.g., "Original Photo," "AI-Generated Simulation," the non-scorable/insufficient-evidence state labels) is explicitly left open by `PHASE2_REPORT_DESIGN_SPEC.md` §11.1, §26 item 7, which routes exact wording decisions to this document — but this document also does not finalize them, because no upstream product/legal sign-off exists for that copy. This document defines the *content rules governing* that copy (what it must and must not communicate), not the final approved strings.
- **Insufficient-evidence and structurally-non-scorable presentation wording** remains 🔴 per `PHASE2_SCORING_SPEC.md` §16, §27 item 4 and `PHASE2_REPORT_DESIGN_SPEC.md` §10.1. This document defines the *distinction* the narrative must preserve, not the final copy.
- **Confidence display to end users** remains 🔴 per `PHASE2_SCORING_SPEC.md` §27 item 3 and `PHASE2_REPORT_DESIGN_SPEC.md` §26 item 2. This document writes content rules assuming confidence is shown (the design spec's recommended default), while flagging that if confidence display is rejected, the `ConfidenceIndicator`-related content rules below simply do not apply, with no other content impact.

---

## 2. Document Purpose (Restated) / Scope

This document defines:

- report section content, in the section order fixed by `PHASE2_REPORT_DESIGN_SPEC.md` §4
- content ordering within and across sections
- narrative structure and content responsibilities per section
- required vs. optional content per section
- score explanation placement and score/confidence separation rules
- evidence-reference (traceability) language rules
- feature-section content structure (one reusable template for all eleven areas)
- multi-angle observation structure
- recommendation content structure
- Before/After explanatory content
- summary content
- disclaimer/microcopy content requirements
- missing/unavailable-content behavior at the content layer
- AI narrative-generation constraints (hallucination safety, score/narrative consistency)

This document does **not** define:

- CSS, layout, colors, typography, or any visual/PDF implementation (`PHASE2_REPORT_DESIGN_SPEC.md`)
- React components or any frontend code
- database schema (`PHASE2_DATABASE.md`)
- API endpoints or response shapes (`PHASE2_API_SPEC.md`), beyond referencing already-confirmed field names where necessary to stay grounded (§0)
- exact report field paths / JSON data mapping (`PHASE2_REPORT_DATA_MAPPING.md`, future)
- scoring formulas, weights, or thresholds (`PHASE2_SCORING_SPEC.md`)
- CV algorithms
- the image-generation model or provider (`PHASE2_REQUIREMENTS_ANALYSIS.md` §12 explicitly leaves this undecided)
- implementation tasks (`TASKS.md`)

---

## 3. Preserve Phase 1 Report Content Continuity

### 3.1 Phase 1 Content Rules That Remain Unchanged

| Phase 1 concept | Phase 1 source | Treatment in Phase 2 |
|---|---|---|
| Evidence-first explanations — every claim paired with reasoning, never a bare number/label | `REPORT_TEMPLATE.md` §2, §11 | ✅ Unchanged — extended with explicit multi-pose traceability language (§17) |
| Objective, professional, non-judgmental, evidence-based, actionable, clear, supportive, never-exaggerate, never-diagnose, never-shame writing rules | `REPORT_TEMPLATE.md` §11 | ✅ Unchanged in full — restated and extended in §23 with Phase-2-specific additions (score/confidence language, AI-generation labelling) |
| General/cosmetic, non-clinical recommendation boundary | `REPORT_TEMPLATE.md` §2, §8, §11 | ✅ Unchanged; extended to explicitly cover Before/After framing (§20) |
| Descriptive, never-diagnostic language for findings | `REPORT_TEMPLATE.md` §11 | ✅ Unchanged |
| Consistent structure across all eleven feature areas (one reusable template) | `REPORT_TEMPLATE.md` §6 | ✅ Unchanged principle; the template itself is extended with new fields (§13) |
| Concise per-feature summary followed by deeper detailed findings | `REPORT_TEMPLATE.md` §6 (Summary field), §5.4.1 vs. detail split | ✅ Unchanged pattern, reused for the feature-level summary/detail split (§14–§15) |
| Standing, non-AI-generated disclaimer; never silently omitted or shortened | `REPORT_TEMPLATE.md` §5.2 | ✅ Unchanged; extended only with new content the Phase 2 additions genuinely require (§6) |
| Three-tier recommendation priority system (Priority / Recommended / Consider) | `REPORT_TEMPLATE.md` §8.1 | ✅ Unchanged — no new tier is introduced (§19) |
| Four fixed Closing Summary categories (Key Takeaways, Strengths, Areas for Improvement, Next Steps) | `REPORT_TEMPLATE.md` §5.16–§5.17 | ✅ Unchanged structure; content may now additionally draw on scoring as one signal (§21) |
| All eleven feature areas always present, regardless of questionnaire answers or evidence completeness | `REPORT_TEMPLATE.md` §5.5–§5.15, §7 | ✅ Unchanged — reinforced as a hard rule throughout (§13, §24) |
| Questionnaire answers affect emphasis/recommendation depth, never section existence | `REPORT_TEMPLATE.md` §7, §9 | ✅ Unchanged; extended with the explicit measurement-vs-interpretation boundary from `PHASE2_SCORING_SPEC.md` §17 (§22) |
| Graceful content degradation — never a blank section, never a fabricated finding | `REPORT_TEMPLATE.md` §12 | ✅ Unchanged principle; extended to the new Phase 2 optional content types (score, derived evidence, Before/After) in §24 |
| Confidence shown as a qualitative label, never a numeric percentage | `REPORT_TEMPLATE.md` §6, §11 | ✅ Unchanged, now formalized as a hard content rule in §9 given Phase 2's numeric scoring |

### 3.2 Phase 2 Content Additions / Extensions

| New/extended content responsibility | Confirmed by | Section |
|---|---|---|
| Overall score interpretation text (pre- and post-payment) | `PHASE2_REQUIREMENTS_ANALYSIS.md` §11; `PHASE2_SCORING_SPEC.md` §4 | §8 |
| Score ≠ confidence narrative rules; non-scorable / insufficient-evidence narrative states | `PHASE2_SCORING_SPEC.md` §12, §15, §16 | §9 |
| Radar/harmony chart accompanying text | `PHASE2_REQUIREMENTS_ANALYSIS.md` §11 | §10 |
| Multi-pose evidence overview narrative | `PHASE2_REQUIREMENTS_ANALYSIS.md` §6 | §11 |
| Original / derived / generated evidence caption content | `PHASE2_REPORT_DESIGN_SPEC.md` §11 | §12 |
| Multi-angle observation narrative synthesis per feature | `PHASE2_REQUIREMENTS_ANALYSIS.md` §8, §9 | §16 |
| Before/After explanatory content | `PHASE2_REQUIREMENTS_ANALYSIS.md` §12 | §20 |
| Hallucination/evidence-safety rules for the narrative layer | `PHASE2_SCORING_SPEC.md` §18 | §24 |
| Locked vs. unlocked content behavior at the content layer | `PHASE2_API_SPEC.md` §22.1 | §26 |
| Legacy Phase 1 report content compatibility | `PHASE2_API_SPEC.md` §18.1 | §27 |

No Phase 1 content rule is discarded. Every Phase 2 addition either extends an existing Phase 1 content contract (e.g., the Feature Section Template, §13) or adds a new, additive content responsibility that did not exist in Phase 1 (e.g., score interpretation, §8–§9), consistent with `REPORT_TEMPLATE.md` §14's own "additive, not restructuring" extensibility principle.

---

## 4. Report Content Architecture

This document follows the section order confirmed by `PHASE2_REPORT_DESIGN_SPEC.md` §4.1 without redesigning it. Content responsibilities are defined for:

1. Cover (§5)
2. Disclaimer (§6)
3. Introduction (§7)
4. Table of Contents *(mechanical; no content-layer rules beyond reflecting the section list below — not separately defined)*
5. Overview / Summary of Findings (§8–§10)
6. Multi-Pose Evidence Overview (§11)
7. Eleven Feature Analysis Sections (§13–§20)
8. Closing Summary (§21)
9. AI-generated visualization disclaimer reinforcement *(content defined inline within §20's Before/After rules and §6's disclaimer extension — not a separate standalone section)*
10. Closing Page / Appendix *(unchanged from `REPORT_TEMPLATE.md` §5.18 — no Phase 2 content change identified; not redefined here)*
11. Report metadata, where applicable *(unchanged from `REPORT_TEMPLATE.md` §4, extended only per `PHASE2_REPORT_DESIGN_SPEC.md` §6.1's optional `scoring_version` footer note — a design-layer, not content-layer, concern)*

For each section with a genuine Phase 2 content responsibility, the sections below define: purpose, required content, optional content, content-generation rules, and content that must not appear.

---

## 5. Cover Content

### 5.1 Purpose

Unchanged from `REPORT_TEMPLATE.md` §5.1: first impression, identity and trust framing. Its content responsibilities are not expanded by Phase 2 — only the presentation may optionally gain a hero image (`PHASE2_REPORT_DESIGN_SPEC.md` §5), which is a design decision requiring no narrative content of its own.

### 5.2 Required Content (static, never AI-generated)

- Report title
- User-facing name/identity, where captured
- Generation date
- Brand/logo static text

### 5.3 Optional Content

- A short, human-readable report reference code (🔵 per `PHASE2_REPORT_DESIGN_SPEC.md` §5, de-emphasized, never the raw internal analysis ID)

### 5.4 Content That Must NOT Appear

Consistent with `REPORT_TEMPLATE.md` §5.1's "must not reveal any finding, score, or recommendation" rule, extended explicitly for Phase 2:

- Overall score or any numeric value
- Confidence label
- Any synthesis/summary sentence (belongs to the Introduction/Overview, §7–§8)
- Any feature-level content
- Any technical/infrastructure detail (model names, internal IDs, storage references)

The optional Front Face hero image, where used, is a design decision (`PHASE2_REPORT_DESIGN_SPEC.md` §5) and requires no narrative generation — it is not captioned with findings.

---

## 6. Disclaimer Content

### 6.1 Purpose

Unchanged from `REPORT_TEMPLATE.md` §5.2: sets the legal/expectational frame before any finding is read. Content is standing, legally-reviewed copy — **never AI-generated**, never omitted, never shortened per-report.

### 6.2 Required Content

The disclaimer must establish, in substance (exact copy remains a legal/product sign-off item, unchanged from `REPORT_TEMPLATE.md` §5.2):

- This is an AI-assisted facial appearance analysis
- It is informational/cosmetic in nature
- It is not a medical diagnosis
- It is not a clinical assessment
- It is not surgical planning
- It does not detect disease
- Recommendations are general/cosmetic, not treatment
- Numeric scores are not attractiveness/beauty judgments (directly enforcing `PHASE2_REQUIREMENTS_ANALYSIS.md` §11's confirmed exclusion)
- AI-generated Before/After images are simulations
- Simulated images are not guaranteed real-world outcomes

### 6.3 Content-Generation Rules

- No alarming or excessively defensive legal language — tone remains calm and confident, consistent with `REPORT_TEMPLATE.md` §11's "professional, non-judgmental" writing rules.
- Detailed legal wording is kept separate from feature-analysis prose; the disclaimer is not repeated in full at the top of every feature section — only the short inline reminder already established by `REPORT_TEMPLATE.md` §8, §12 for Priority-tier items, extended to cover Before/After content specifically (§20).

### 6.4 Content That Must NOT Appear

- Score/beauty-judgment language of any kind
- Medical/surgical terminology anywhere in the disclaimer's surrounding chrome

---

## 7. Introduction Content

### 7.1 Purpose

Unchanged in kind from `REPORT_TEMPLATE.md` §5.3 — teaches the reader how to interpret what follows — extended to cover the seven-pose evidence basis and, where scoring is present, the score/confidence vocabulary.

### 7.2 Required Content

- A synthesized (never verbatim) statement of what informed the analysis: the user's photo evidence and their questionnaire answers, per `REPORT_TEMPLATE.md` §5.3's existing synthesis rule
- ✅ A statement that the analysis uses **multiple validated facial views** (the seven-pose capture), not a single photo — this is the primary Phase 2 addition to this section
- A statement that questionnaire context may personalize interpretation and recommendations, not measurements (§22)
- A statement that the report covers the same eleven feature areas: Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears
- Where scoring is present for the analysis: a plain-language explanation that scores and confidence are separate concepts (§9), extending `REPORT_TEMPLATE.md` §5.3's existing vocabulary-setting role
- A statement that recommendations are appearance/cosmetic guidance, not medical advice

### 7.3 Content-Generation Rules

- Must not repeat individual questionnaire answers verbatim — synthesize by theme, unchanged from `REPORT_TEMPLATE.md` §5.3.
- Must not explain technical implementation. Explicitly avoid mentioning: MediaPipe, OpenCV, model/provider names, database/storage architecture, internal CV pipelines, internal scoring formulas, or any other infrastructure detail — none of these is a user-facing requirement in any upstream document.
- Establishes vocabulary (score, confidence, evidence, priority tier) reused without re-explanation in every later section, extending `REPORT_TEMPLATE.md` §5.3's existing relationship rule.

### 7.4 Content That Must NOT Appear

- Raw question IDs or a question-by-question answer dump
- Any specific finding, score value, or recommendation (these belong to the Overview onward)
- Implementation/infrastructure detail (see above)

---

## 8. Overview / Summary of Findings Content

Sits within the single Overview page confirmed by `PHASE2_REPORT_DESIGN_SPEC.md` §4.2 — this section does not introduce a separate "scoring page."

### 8.1 Required Content

- Overall score, where present for the analysis (✅ pre-payment-visible per `PHASE2_REQUIREMENTS_ANALYSIS.md` §11)
- Overall confidence, where present and where confidence display is adopted (🔴 §26 item 2 of `PHASE2_REPORT_DESIGN_SPEC.md`; see §9.4 below)
- A short interpretation sentence explaining what the overall score reflects: facial harmony, symmetry, proportions, and feature balance, in neutral non-clinical framing — directly implementing `PHASE2_SCORING_SPEC.md` §4's confirmed overall-score meaning
- Radar/harmony chart accompanying context (§10)
- Key strengths/highlights — extends `REPORT_TEMPLATE.md` §5.4.1's synthesis-statement role
- Important observations
- Recommended focus areas, cross-referenced to the eleven feature sections

### 8.2 Optional Content

- A short reference to which features contributed to the overall score, where the underlying data (`overall_score_contributing_features`, per `PHASE2_API_SPEC.md` §15.2) supports it — narrative-level acknowledgment only, not a re-derivation of the aggregation itself

### 8.3 Content-Generation Rules — The Governing Boundary

**The LLM must NEVER calculate the overall score.** This is the single most important rule in this section, directly implementing `PHASE2_SCORING_SPEC.md` §18's LLM-boundary framing:

- **Score generation is the deterministic scoring layer's responsibility.**
- **Score explanation is this narrative/report layer's responsibility.**

The narrative must not:

- modify the score
- round or recalculate it independently
- infer a missing feature score
- invent a feature score
- derive a new "beauty score" or any alternative scoring dimension not returned by the scoring layer
- create a ranking of features not present in the authoritative `feature_scores` / `overall_score_contributing_features` data

### 8.4 Content That Must NOT Appear

- A synthesis statement that merely concatenates eleven feature one-liners (the existing anti-pattern already prohibited by `REPORT_TEMPLATE.md` §5.4.1, restated here because Phase 2 scoring makes this shortcut more tempting, not because the rule itself changed)
- Any numeric value the narrative computed itself

---

## 9. Score Interpretation Rules

A dedicated, cross-cutting section governing how narrative text discusses scores anywhere in the report (Overview, feature sections, Closing Summary).

### 9.1 Score ≠ Confidence

A high score does not imply high confidence; a lower score does not imply low confidence. These are described as two independent dimensions, directly implementing `PHASE2_SCORING_SPEC.md` §15's confirmed hard separation. Narrative text must never merge them into a single implied judgment (e.g., never phrase a low-confidence-but-moderate-score result as if the score itself were weak).

### 9.2 Missing Score ≠ Zero

Where `scoring_status` indicates `score: null` (per `PHASE2_API_SPEC.md` §15.2's confirmed shape), the narrative must never render or imply:

- "0"
- "zero score"
- "poor score"
- "failed score"
- "bad result"

The narrative instead uses non-numeric, non-judgmental language appropriate to which of the three states applies (§9.3).

### 9.3 The Three States, Narrative Treatment

Directly implementing `PHASE2_SCORING_SPEC.md` §16 and `PHASE2_REPORT_DESIGN_SPEC.md` §10.1:

| State | Narrative must communicate | Narrative must NOT communicate |
|---|---|---|
| **A. Scorable with numeric score** | The score, paired with its confidence (where shown), plus qualitative interpretation | An implied second, unstated score |
| **B. Structurally non-scorable** | This feature does not have a validated numeric methodology at all — a methodology-level, not per-analysis, fact | An implied numeric evaluation of any kind; must not read as "this feature failed to score" |
| **C. Scorable, insufficient evidence** | This particular analysis's evidence was not sufficient to responsibly compute a score this time — distinct in wording from state B | Must not be conflated with state B; must not imply the user did anything wrong |

🔴 Exact wording for states B and C remains open per `PHASE2_SCORING_SPEC.md` §27 item 4 and `PHASE2_REPORT_DESIGN_SPEC.md` §10.1 — this document specifies only that the two states must be **distinguishable from each other in narrative language**, and both distinguishable from state A. See §30.

### 9.4 Confidence Display Dependency

🔴 Whether qualitative confidence is shown to end users at all remains open (`PHASE2_SCORING_SPEC.md` §27 item 3). All confidence-related content rules in this document apply conditionally: if confidence display is adopted, the rules in §9.1 and elsewhere govern its narrative treatment; if rejected, confidence-related content is simply omitted from the narrative with no other content impact, mirroring `PHASE2_REPORT_DESIGN_SPEC.md` §26 item 2's stated fallback posture.

### 9.5 Content-Generation Rules

- Confidence, where shown, is always expressed as a qualitative label (High/Medium/Low or equivalent), never a numeric percentage — extending `REPORT_TEMPLATE.md` §6, §11's existing Phase 1 rule to Phase 2's numeric-score context.
- A score is never described using beauty/attractiveness language (e.g., "gorgeous," "unattractive") — directly enforcing `PHASE2_REQUIREMENTS_ANALYSIS.md` §11's confirmed exclusion.

---

## 10. Radar / Harmony Chart Content

### 10.1 Purpose

The template defines only the **textual context accompanying** the chart — never the chart's underlying values, which are a pure presentation of `scoring.feature_scores` per `PHASE2_REPORT_DESIGN_SPEC.md` §7.1 and `PHASE2_API_SPEC.md` §17.1.

### 10.2 Required Content

- A short heading
- A short explanation of what the chart represents (facial harmony, symmetry, proportions, feature balance — mirroring §8.1's overall-score interpretation content) — expressed as spanning **the feature areas for which authoritative numeric scoring is available**, not as spanning all eleven feature areas; all eleven feature *sections* remain present in the report (§13.1), but the chart's axes reflect only what `scoring.feature_scores` actually provides, per the axis policy governed by `PHASE2_SCORING_SPEC.md` and `PHASE2_REPORT_DESIGN_SPEC.md` (§10.3)
- An accessible text/tabular summary equivalent, where required by the design spec's accessibility rule (`PHASE2_REPORT_DESIGN_SPEC.md` §7.5) — content responsibility only; the tabular format itself is a design concern
- A short explanation for any axis in a non-numeric/unavailable state (structurally non-scorable or insufficient evidence), consistent with §9.3

### 10.3 Content-Generation Rules — Hard Boundary

The chart's accompanying text must never:

- calculate chart values
- normalize values
- invent missing vertices
- invent axis scores
- convert a `null` score to a `0` in either the chart or its caption
- describe the chart's implementation (this is a design-layer concern, not content)

The chart is a presentation of scoring-engine output; its caption explains, it never contributes new numbers.

---

## 11. Multi-Pose Evidence Overview Content

### 11.1 Purpose

Establishes, once, that the enriched analysis is grounded in seven validated original images, before the reader encounters feature-specific subsets of that evidence — mirroring `PHASE2_REPORT_DESIGN_SPEC.md` §8.1's design rationale at the content layer.

### 11.2 The Seven Poses (fixed, unchanged)

1. Front Face
2. Left Profile
3. Right Profile
4. Left 45°
5. Right 45°
6. Smile
7. Top of Head

No pose is added, removed, or renamed by this document.

### 11.3 Required Content

- A short section introduction explaining that the seven images together form the evidence base for the analysis
- Pose labels/captions (naming each pose)
- A short, optional explanation that different views contribute different observations (e.g., profile views add projection information not visible from the front)

### 11.4 Content-Generation Rules

- **Do not generate a long, independent analysis for every pose.** The seven images form one combined evidence set (`PHASE2_REQUIREMENTS_ANALYSIS.md` §9's confirmed "combined evidence set" rule), not seven mini-reports.
- Avoid repetitive, formulaic per-pose narration such as "Front image shows... Left image shows... Right image shows..." unless a specific observation is materially relevant to a specific feature — in which case that observation belongs in the relevant feature section (§16), not here.
- This overview contains only original evidence captions — no derived-evidence or generated-content narration belongs here (§12).

---

## 12. Original vs. Derived vs. Generated Content Labelling

### 12.1 The Three Categories (content responsibility)

Directly extending `PHASE2_REPORT_DESIGN_SPEC.md` §11's three-category distinction to the content layer:

| Category | Content responsibility |
|---|---|
| **A. Original Evidence** | A short, consistent caption identifying the pose (§11.3); never described as anything other than an original photograph |
| **B. Derived Evidence** | A short caption identifying it as a crop or annotation, always traceable to its source pose/original — never described as a new, independent finding separate from the original it derives from |
| **C. AI-Generated Visualization** | A persistent, unmissable caption/label identifying it as AI-generated, simulated, and illustrative — never described in terms that could be mistaken for measured evidence (§20) |

### 12.2 The Core Content Rule

**Narrative and captions must never describe an AI-generated visualization as measured evidence.** Likewise, a derived crop or annotation must always remain traceable to its original evidence in the accompanying text — it is never presented as a standalone, unsourced image.

### 12.3 Content-Generation Rules

- 🔴 Exact category label copy ("Original Photo" / "Analysis Crop" / "Analysis Annotation" / "AI-Generated Simulation" or equivalents) is proposed at the design layer (`PHASE2_REPORT_DESIGN_SPEC.md` §11.1) but not finalized here — this document requires only that the three categories are **never textually interchangeable** and that a caption always distinguishes them, never relying on visual treatment alone to carry the distinction. See §30.
- Category C content must never use medical/surgical/clinical framing (§20.4).

---

## 13. Eleven Feature Sections — Reusable Content Template

### 13.1 The Eleven Feature Areas (fixed, unchanged)

Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears — no area is added or removed, unchanged from `PHASE2_REQUIREMENTS_ANALYSIS.md` §3, §8 and `REPORT_TEMPLATE.md` §5.5–§5.15.

### 13.2 Reusable Structure

Extending, not replacing, the Phase 1 Feature Section Template (`REPORT_TEMPLATE.md` §6):

| Field | Purpose | Required / Optional | Phase 1 origin or Phase 2 addition |
|---|---|---|---|
| **A. Feature name/header** | Names the feature area, carries a priority badge where elevated | Required | ✅ Unchanged from `REPORT_TEMPLATE.md` §6 |
| **B. Feature score/status** | Numeric score + confidence, OR structurally-non-scorable state, OR insufficient-evidence state (§9.3) | Required (the *state* is always present; the numeric value is not guaranteed) | 🆕 Phase 2 addition, replacing/extending Phase 1's single "Overall Score" field with the three-state model |
| **C. Concise feature summary** | One-line "in short" synthesis | Required | ✅ Unchanged pattern from `REPORT_TEMPLATE.md` §6 (Summary field) |
| **D. Detailed findings** | Deeper narrative analysis (§15) | Required | ✅ Extends `REPORT_TEMPLATE.md` §6's Observations field with multi-angle synthesis (§16) |
| **E. Evidence traceability** | The finding is traceable to the relevant original pose(s) for this feature (§13.3, §17); relevant evidence may be referenced and/or rendered inline where useful | Required as traceability; inline rendering of a pose image within the section is a presentation choice, not a content-layer requirement | 🆕 Phase 2 addition — Phase 1 had one photo; Phase 2 has a feature-appropriate pose subset |
| **F. Multi-angle observations** | Narrative noting what different angles revealed, where relevant | Optional — only where materially relevant (§16) | 🆕 Phase 2 addition |
| **G. Optional derived-evidence explanation** | Short caption context for any crop/annotation present | Optional | 🆕 Phase 2 addition (§18) |
| **H. General/cosmetic recommendations** | Actionable, tiered suggestions | Optional — present only where a genuine recommendation applies | ✅ Unchanged from `REPORT_TEMPLATE.md` §6 |
| **I. Optional Before/After explanation** | Selective, only for eligible features | Optional | 🆕 Phase 2 addition (§20) |

**Always-required fields (present, even if brief, in every one of the eleven sections):** A (header), B (score/status), C (summary), D (detailed findings), E (evidence traceability — see §13.3 for what "relevant" means per feature; this requires the finding to be traceable to relevant original evidence, not that an image is physically rendered inside every section).
**Conditionally present fields:** F, G, H, I — present only where the underlying data genuinely supports them, never fabricated to fill a slot.

This structure mirrors `REPORT_TEMPLATE.md` §6's own Required/Optional split, extended with Phase 2's score-state and evidence fields; the "uniform template, brevity not omission" principle (`REPORT_TEMPLATE.md` §7) is preserved unchanged.

### 13.3 Feature-Appropriate Evidence

✅ Reproduces the confirmed pose-to-feature traceability baseline (`PHASE2_REQUIREMENTS_ANALYSIS.md` §8, restated identically at the presentation layer in `PHASE2_REPORT_DESIGN_SPEC.md` §9.2) — content responsibility only; it does not define or constrain CV algorithms or measurement routing.

| Feature | Relevant pose(s) |
|---|---|
| Hair | Front Face + Top of Head |
| Brows | Front Face + Left/Right 45° (where useful) |
| Eyes | Front Face + Left/Right 45° + Smile (where useful) |
| Nose | Front Face + Left Profile + Right Profile + 45° views (where useful) |
| Cheeks | Front Face + Left/Right 45° |
| Jaw | Front Face + Left/Right Profiles + Left/Right 45° |
| Lips | Front Face + Smile + Profile views (where relevant) |
| Chin | Front Face + Left/Right Profiles |
| Skin | Multiple usable facial views |
| Neck | Front Face + Left/Right Profiles |
| Ears | Left Profile + Right Profile |

If a given pose is unavailable or excluded for a specific analysis, it is simply omitted from that section's evidence — this never blocks the section from rendering in full (§24).

### 13.4 Content-Generation Rules

- All eleven sections are always present, regardless of `scoring_status`, evidence completeness, or Before/After eligibility — directly implementing `PHASE2_API_SPEC.md` §18.1's confirmed "all eleven feature keys are always present" rule at the content layer.
- Sections are not required to have identical asset counts or content depth — a section with no derived evidence and no Before/After eligibility is still a complete, valid section, unchanged in principle from `REPORT_TEMPLATE.md` §7's brevity-not-omission rule.
- **Original validated pose evidence is required at the analysis/evidence-model level** (all seven poses exist for every Phase 2 analysis, §11), and every meaningful feature-section finding must remain traceable to that evidence (§17). This does **not** mean every feature section must physically render an inline original pose image — whether, which, and how many original images are rendered inline within a given feature section is a `PHASE2_REPORT_DESIGN_SPEC.md` presentation decision. A feature section that references its supporting evidence in narrative form, without an inline image, is still complete and valid provided traceability is preserved. This is independent of, and does not weaken, the standalone seven-pose Multi-Pose Evidence Overview (§11), which always presents all seven original images once.

---

## 14. Feature Summary Rules

### 14.1 Purpose

Each feature section's summary (§13.2 field C) answers: *"What is the most useful thing the user should understand about this feature?"*

### 14.2 Content-Generation Rules

The summary must:

- be concise (one line, unchanged from `REPORT_TEMPLATE.md` §6)
- be neutral
- be evidence-grounded
- avoid repeating the detailed findings verbatim (§15)
- avoid beauty/ugliness framing
- avoid exaggerated praise or exaggerated criticism
- avoid medical language

The summary must not be forced toward a positive or negative conclusion — a neutral finding is a valid, complete summary, consistent with `REPORT_TEMPLATE.md` §11's "never exaggerate" writing rule.

---

## 15. Detailed Findings

### 15.1 Purpose

The deeper narrative analysis for a feature section (§13.2 field D), extending `REPORT_TEMPLATE.md` §6's Observations field.

### 15.2 Content-Generation Rules

The detailed findings should explain, where supported by available evidence:

- relevant observable characteristics
- multi-angle observations, where meaningful (§16)
- relationships/proportions, where supported
- meaningful asymmetry, where supported
- how questionnaire context affects interpretation, where appropriate (§22)
- what evidence supports the observation (§17)

Not every subsection needs every possible observation type — the narrative should be specific to the evidence actually available for that analysis, not a boilerplate checklist run for every feature regardless of relevance.

---

## 16. Multi-Angle Observation Rules

### 16.1 Governing Traceability

Uses the authoritative pose-to-feature traceability already restated in §13.3, sourced from `PHASE2_REQUIREMENTS_ANALYSIS.md` §8. No new pose-to-feature mapping is invented here.

### 16.2 Content-Generation Rules

The narrative may reference, where relevant to a specific feature:

- frontal appearance
- profile appearance
- 45-degree appearance
- dynamic Smile-pose observations
- Top-of-Head observations

**The report must synthesize multiple views into one coherent feature-level interpretation — it does not analyze each pose independently as seven mini-reports** (restated from §11.4 because the risk of formulaic per-pose narration is highest inside feature sections, where several relevant poses may exist for one feature).

Where views disagree or evidence is uncertain:

- do not hide the uncertainty
- do not invent certainty
- use confidence/evidence-aware language consistent with §9 and the scoring specification's own disagreement-handling posture (`PHASE2_SCORING_SPEC.md` §16)

---

## 17. Evidence Traceability

### 17.1 Content-Generation Rule

Meaningful findings should be traceable to supporting evidence in plain, user-facing language — for example, conceptually: *"most visible in the frontal and 45-degree views"* or *"most apparent when comparing the left and right profile views."*

### 17.2 Content That Must NOT Appear

Raw technical measurement identifiers are never required in user-facing prose. The narrative must never expose:

- storage keys or asset IDs
- database identifiers
- internal measurement or signal names (e.g., the `signals`, `measurements_used`, or `explanation_inputs` fields from `PHASE2_SCORING_SPEC.md` §25, which `PHASE2_API_SPEC.md` §15.2 confirms are explicitly not returned to the client)
- model confidence internals (numeric thresholds, internal scoring mechanics)
- raw CV debugging output

Traceability language stays at the level a normal user can understand — which views supported a finding, not which pixels or landmarks did.

---

## 18. Derived Crop / Annotation Content

### 18.1 Purpose

Optional narrative/caption support for derived evidence (`visual_evidence.derived`, per `PHASE2_API_SPEC.md` §19.1), which the API confirms may be absent, partial, or present for only some features.

### 18.2 Content Support Required for All Combinations

The template must support, without any content-layer error state:

- no derived evidence at all
- crop only
- annotation only
- both
- different derived assets present for different features within the same report

### 18.3 Content-Generation Rule — Hard Rule

**If no derived evidence exists for a feature, the narrative must not generate text saying:**

- "Image unavailable"
- "Crop failed"
- "Annotation missing"

...unless an actual user-relevant error genuinely needs to be communicated (which is distinct from the ordinary, expected case of a P1 enhancement simply not being present for that feature — `PHASE2_API_SPEC.md` §19.1 confirms `derived` absence is a normal, valid state, never a failure). Where no derived evidence exists, the section's content simply omits derived-evidence-specific narrative — it never generates placeholder or apologetic text for its absence.

Derived evidence is never a precondition for completing a feature section (§13.4).

---

## 19. Recommendation Template

### 19.1 Content Boundary (unchanged from Phase 1, restated for Phase 2 emphasis)

Recommendations must remain:

- general
- cosmetic
- appearance-oriented
- practical
- non-clinical

Using the existing Phase 1 three-tier priority system (`REPORT_TEMPLATE.md` §8.1) — no new tier is introduced.

### 19.2 Allowed Categories

Consistent with `PHASE2_REQUIREMENTS_ANALYSIS.md` §13's confirmed boundary: hairstyle/grooming, eyebrow styling, facial-hair styling, general skincare presentation, clothing/style considerations where relevant, and other non-clinical appearance guidance.

### 19.3 Content That Must NOT Appear

Directly enforcing `PHASE2_REQUIREMENTS_ANALYSIS.md` §13's confirmed exclusions:

- diagnosis
- prescription medication advice
- surgical planning
- treatment plans
- disease claims
- guaranteed outcomes
- clinical protocols (including any phased/staged "treatment protocol" structure — `PHASE2_REQUIREMENTS_ANALYSIS.md` §16's explicit non-goal)

### 19.4 Language Register

Prefer tentative, non-prescriptive phrasing:

- "may complement..."
- "could consider..."
- "may help emphasize..."
- "one option is..."

Avoid absolute or promissory phrasing:

- "you must..."
- "you need surgery..."
- "this will fix..."
- "this guarantees..."

### 19.5 No Fabricated Filler Recommendations

**The narrative layer must never invent a recommendation merely because the feature-section template (§13.2, field H) contains a recommendation slot.** A recommendation is content only where it is genuinely supported by available evidence and, where relevant, questionnaire context (§22) — never a generic suggestion manufactured to avoid leaving the slot empty.

- If no meaningful, evidence-supported recommendation is appropriate for a feature in a given analysis, the section simply has no recommendation content — consistent with field H's existing "Optional — present only where a genuine recommendation applies" status (§13.2) and with `REPORT_TEMPLATE.md` §6's identical Phase 1 rule.
- This does not remove or narrow any upstream requirement concerning whether the recommendation *area itself* (the slot in the template) remains present in the section structure — the template field continues to exist for every feature; it is the fabrication of unsupported content to fill it that is prohibited, not the field.
- Where evidence is thin, the correct response is reduced recommendation specificity or an absent recommendation — never generic filler content invented to preserve the appearance of completeness. This directly extends the document's governing evidence-safety principle (§24.3): *"Missing evidence should reduce specificity, not increase speculation."*

### 19.6 Recommendation Confidence Is Not Scoring Confidence

**This document does not introduce a new Phase 2 recommendation-confidence concept.** No upstream document (`PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_API_SPEC.md`, `PHASE2_REPORT_DESIGN_SPEC.md`) defines a recommendation-level confidence or certainty indicator, and this document does not invent one.

- **Feature scoring confidence (§9) and recommendation certainty are separate concepts.** A feature's `scoring_status`/`confidence` value describes the reliability of its *numeric score* — it must not automatically become, or be silently reused as, the confidence/certainty behind a *recommendation* for that feature. The two are not interchangeable, even though they may both draw on the same underlying evidence quality.
- If Phase 1's `REPORT_TEMPLATE.md` §6 already supports an existing per-recommendation qualitative indicator, that existing Phase 1 mechanism may be preserved only where it is genuinely backed by authoritative data or business logic already defined there — it is not extended or reinterpreted by this document.
- **The LLM must not calculate or infer a recommendation-confidence value.** This mirrors the score/narrative boundary already established in §8.3 and §25: the narrative layer explains and contextualizes, it does not generate new confidence figures of any kind, for scores or for recommendations.
- Any recommendation-level confidence/certainty treatment beyond what Phase 1 already establishes is 🔵 optional/proposed, not required, unless and until an authoritative upstream document defines one (see §30).

---

## 20. Before/After Content Template

### 20.1 Selectivity

🔵 Before/After is **not** assumed for every feature. It applies only to features present in `before_after_available_features` (`PHASE2_API_SPEC.md` §18.1) — a feature with no eligible cosmetic recommendation simply has no Before/After content in its section, not a "not applicable" placeholder, directly mirroring the confirmed API asymmetry (`PHASE2_API_SPEC.md` §20.2). The section's full written analysis and score, where present, remain complete regardless.

### 20.2 States and Required Content

| State | Required content |
|---|---|
| **Not eligible** | No Before/After content block at all for that feature |
| **Pending / generating** | A short, lightweight in-progress note; the rest of the section's content (score, findings, recommendations) is entirely unaffected |
| **Generated** | Full Before/After explanatory content (§20.3) |
| **Failed** | A short, isolated note that the optional visualization could not be generated — see §20.4 |

### 20.3 Content Responsibilities — Generated State

**Before:**
- Identifies the original evidence already established for that feature (reused, not a new asset — `PHASE2_REPORT_DESIGN_SPEC.md` §13.2)

**After:**
- Clearly identifies the image as an AI-generated simulation
- Explains what cosmetic/styling recommendation is being illustrated
- States that it is illustrative
- Does not promise a real-world outcome

### 20.4 Content That Must NOT Appear

Directly enforcing `PHASE2_REQUIREMENTS_ANALYSIS.md` §12's confirmed constraints, this content must never imply:

- a medical result
- a surgical result
- a guaranteed transformation
- a predicted treatment outcome

**If generation fails,** the content communicates only that the optional visualization could not be generated — directly implementing `PHASE2_API_SPEC.md` §21's confirmed rule that a `failed` status never says "Analysis failed." The base report and that feature's written analysis remain fully valid and are never described as failed or incomplete because of a Before/After failure.

---

## 21. Closing Summary

### 21.1 Structure (unchanged from Phase 1)

Preserves the four-category structure confirmed in `REPORT_TEMPLATE.md` §5.16:

1. Key Takeaways
2. Strengths
3. Areas for Improvement
4. Next Steps / Action Items

### 21.2 Phase 2 Extension

The summary may use authoritative scoring results (`feature_scores`, `overall_score_contributing_features`) as **one signal** informing which items surface — the LLM must not invent a ranking formula or ranking not already present in the authoritative data, extending §8.3's overall-score boundary to this section.

### 21.3 Content-Generation Rules

Avoid language such as:

- "Your worst features are..."
- "Top weaknesses..."
- "Lowest beauty features..."

Use neutral framing such as:

- "Areas worth focusing on..."
- "Features with the most practical opportunities..."
- "Recommended focus areas..."

...consistent with `REPORT_TEMPLATE.md` §5.16's existing "descriptively, never judgmentally" rule for the Areas for Improvement category.

Every item in Next Steps must trace back to a recommendation already shown earlier in the report — unchanged from `REPORT_TEMPLATE.md` §5.17; this section never introduces new findings.

---

## 22. Questionnaire Personalization

### 22.1 Unchanged Input

The existing 23-question questionnaire is unchanged in Phase 2 (`PHASE2_REQUIREMENTS_ANALYSIS.md` §4, P2-09).

### 22.2 What Questionnaire Answers MAY Influence

Directly implementing `PHASE2_SCORING_SPEC.md` §17's confirmed boundary, questionnaire answers may influence **emphasis, depth, recommendation relevance, and personalization**, according to the authoritative questionnaire and data-mapping rules — specifically:

- contextual explanation
- recommendation relevance
- personalization of report content
- which observations are emphasized in the narrative, and in how much depth
- closing-summary prioritization signal, where authoritative logic already permits (§21.2)

This document does not itself define the exact mechanics of how a given questionnaire answer maps to a given emphasis/depth/priority outcome (e.g., any specific numeric rule such as how many feature areas a user may flag, or how a flagged area's position or depth is determined). That field-level mapping is the responsibility of the authoritative questionnaire specification and the future `PHASE2_REPORT_DATA_MAPPING.md` — this document is not the authority for it and does not invent one here.

### 22.3 What Questionnaire Answers MUST NOT Influence

- objective CV measurements
- any computed feature score or the overall score
- a substitute for missing visual evidence
- any unsupported conclusion not grounded in actual evidence

### 22.4 Content-Generation Rule

The narrative must clearly separate, in substance if not always in explicit labelling: **observed facial evidence** from **user-provided preference/context**. A recommendation informed by a questionnaire answer should read as "informed by," never as "measured from," that answer.

---

## 23. Content Quality Rules

### 23.1 Governing Tone (extends `REPORT_TEMPLATE.md` §11, unchanged in substance)

Report content should be:

- clear
- specific
- concise but informative
- evidence-grounded
- professional
- calm
- respectful
- non-judgmental
- understandable to a normal user

### 23.2 Content to Avoid

- repetitive boilerplate
- excessive technical terminology
- vague AI filler
- excessive adjectives
- unsupported certainty
- exaggerated praise
- exaggerated criticism
- attractiveness ranking
- beauty ranking
- clinical terminology
- deterministic promises

### 23.3 Cross-Section Repetition Rule

Avoid repeating the same observation verbatim across summary, detailed findings, recommendation, and closing summary, unless repetition materially improves understanding (e.g., a Priority-tier item deliberately re-surfaced in Next Steps, per `REPORT_TEMPLATE.md` §5.17) — each section should add something the others do not.

---

## 24. Hallucination / Evidence Safety Rules

### 24.1 Purpose

A dedicated, strong section for the report-generation AI, directly implementing `PHASE2_SCORING_SPEC.md` §18's "LLM SHOULD NOT" boundary at the content layer.

### 24.2 The Narrative Layer MUST NOT Invent

- measurements
- scores
- confidence
- asymmetry
- proportions
- pose observations
- questionnaire answers
- visual evidence
- recommendation eligibility
- Before/After availability

### 24.3 Governing Principle

**If evidence is missing, say less.** The narrative must not compensate for missing evidence by inventing plausible-sounding facial-analysis content. Where authoritative structured data indicates a feature is unavailable, insufficient, or uncertain, the narrative must preserve that state rather than smoothing over it.

> "Missing evidence should reduce specificity, not increase speculation."

This is a hard rule with no exceptions for narrative quality, reader engagement, or report completeness.

---

## 25. Score / Narrative Consistency

### 25.1 Prohibited Contradictions

The report-generation layer must avoid contradictions such as:

- Score data indicates a feature is relatively balanced, but the narrative calls it severely problematic.
- Confidence is low, but the narrative uses absolute certainty.
- A feature is structurally non-scorable, but the narrative implies a numeric evaluation anyway.

### 25.2 Content-Generation Rule

The narrative layer uses score and confidence as **context**, never recalculates them (§8.3, §9). Where confidence is lower, narrative certainty must be correspondingly more restrained — a low-confidence finding is never described with the same certainty as a high-confidence one.

---

## 26. Locked vs. Unlocked Content

Follows `PHASE2_API_SPEC.md` §22.1 and `PHASE2_REPORT_DESIGN_SPEC.md` §14 exactly — this document does not reopen the payment-gating boundary.

### 26.1 Pre-Payment Content

- Overall score/confidence, where confirmed visible (`PHASE2_API_SPEC.md` §13, §22.1)
- Locked feature analysis (no narrative content generated/shown for the eleven detailed sections)
- Locked feature scores
- Locked radar chart
- Locked Before/After
- Visual evidence: 🔴 follows the current conservative posture pending the open upstream product decision (`PHASE2_API_SPEC.md` §22.1, `PHASE2_REPORT_DESIGN_SPEC.md` §14.1, §26 item 5) — this document does not resolve it more permissively than upstream already has

### 26.2 Post-Payment Content

- Complete analysis (all eleven feature sections in full)
- Complete feature scores, where available per `scoring_status`
- Complete chart
- Complete visual evidence
- Complete recommendations
- Eligible Before/After content
- PDF download

### 26.3 Content-Generation Rules

- No teaser text may leak locked analysis — a locked feature section's summary or preview text (if any exists at the design layer) must never contain content specific enough to substitute for the full unlocked section.
- Summaries visible pre-payment (e.g., the overall score interpretation, §8) must never expose a hidden feature-level score through implication or specificity.

---

## 27. Legacy Phase 1 Reports

### 27.1 Discriminator

Follows the `capture_model` discriminator confirmed in `PHASE2_API_SPEC.md` §18.1 and §23 of `PHASE2_REPORT_DESIGN_SPEC.md` — this is the single switch determining which content structure governs a given report instance.

### 27.2 Legacy Content Rules

Where `capture_model: "legacy"`, the report continues using the existing, unmodified Phase 1 content structure (`REPORT_TEMPLATE.md`) in full. The Phase 2 content rules in this document (score/confidence content, seven-pose overview, radar-chart context, Before/After content) **do not apply** to a legacy report. Specifically, a legacy report's content must never fabricate:

- Phase 2 scores
- seven-pose observations
- radar-chart explanations
- Before/After content

### 27.3 Activation Rule

Phase 2 content rules apply only to reports where `capture_model: "phase2"`. There is no partial/hybrid content state — a report is generated entirely per one content system or the other.

---

## 28. Required vs. Optional Content Matrix

| Content element | Required / Optional | Applicable state | Source authority | Can be omitted? | Fallback behavior |
|---|---|---|---|---|---|
| Overall score | Required, where analysis has scoring | Phase 2 only | `PHASE2_API_SPEC.md` §15.2 | Yes — legacy reports (§27) | Synthesis statement stands alone without a score element |
| Overall confidence | 🔴 Conditionally required | Phase 2 only, pending §9.4 | `PHASE2_SCORING_SPEC.md` §27 item 3 | Yes | Omitted from narrative entirely if confidence display is rejected |
| Radar chart context | Required, where chart is shown | Phase 2 only | `PHASE2_REPORT_DESIGN_SPEC.md` §7 | Yes — legacy reports | Chart element does not render; no accompanying text needed |
| Seven-pose overview | Required | Phase 2 only | `PHASE2_REQUIREMENTS_ANALYSIS.md` §6 | Yes — legacy reports | Original single-photo presentation used instead (§27) |
| Each feature section (×11) | Required | Always | `REPORT_TEMPLATE.md` §5.5–§5.15; `PHASE2_API_SPEC.md` §18.1 | No | N/A — always present |
| Feature score/status | Required (state always present) | Always, once scoring exists | `PHASE2_SCORING_SPEC.md` §16 | No — the *state* is never omitted; the numeric value may be absent | Non-numeric state shown per §9.3 |
| Feature confidence | 🔴 Conditionally required | Only alongside an actual score | `PHASE2_API_SPEC.md` §15.2 | Yes — never shown standalone | Omitted where `score: null` |
| Original evidence (poses) | Required at the evidence-model level (traceability); inline rendering within a given feature section is a presentation choice, not a per-section content requirement | Always, once analysis completes | `PHASE2_API_SPEC.md` §19.1 | No — the underlying evidence is never absent; a section's inline image display may vary | N/A — always populated; per-section inline display governed by `PHASE2_REPORT_DESIGN_SPEC.md` |
| Derived crop | Optional | Per feature, per analysis | `PHASE2_API_SPEC.md` §19.1 | Yes | Simply omitted, no placeholder (§18.3) |
| Annotation | Optional | Per feature, per analysis | `PHASE2_API_SPEC.md` §19.1 | Yes | Simply omitted, no placeholder (§18.3) |
| Recommendation | Optional | Per feature | `REPORT_TEMPLATE.md` §6 | Yes | Section remains complete without one |
| Before/After | Optional, selective | Only eligible features | `PHASE2_API_SPEC.md` §18.1, §20.2 | Yes | No block shown at all, not "not applicable" (§20.1) |
| Closing summary | Required | Always | `REPORT_TEMPLATE.md` §5.16 | No | N/A |
| Disclaimer | Required | Always | `REPORT_TEMPLATE.md` §5.2 | No | N/A — never silently omitted or shortened |

---

## 29. Template Content Contract

Conceptual only — **not an API schema and not a database schema.** Illustrates content responsibility for one feature section:

```
Feature Section
├── Feature identity            (name, priority badge where elevated)
├── Score/status context        (scoring_status: score+confidence | structurally_non_scorable | scorable_insufficient_evidence)
├── Short summary                (§14)
├── Detailed findings            (§15)
├── Evidence references          (which relevant poses supported the finding, §17)
├── Multi-angle observations     (optional, §16)
├── Optional derived-evidence explanation  (§18)
├── Recommendations              (optional, tiered, §19)
└── Optional Before/After explanation      (§20)
```

`scoring_status` and its associated `score`/`confidence` fields are used here only because they already exist in the authoritative upstream contract (`PHASE2_API_SPEC.md` §15.2, `PHASE2_SCORING_SPEC.md` §25) — no new field name is invented by this document, and this contract does not define any field not already confirmed upstream.

---

## 30. Open Content Decisions

Carried forward, not resolved here, using ✅ Confirmed / 🔵 Proposed / 🔴 Open-TBD:

### 🔴 Open / TBD (require product, legal, or upstream-spec resolution)

1. **Final score scale.** A 0–100 scale is written for throughout this document's illustrative language, but remains only a recommendation per `PHASE2_SCORING_SPEC.md` §14/§27 item 1. If a different scale is confirmed, the interpretive language in §8–§9 needs proportional adjustment, not a rewrite.
2. **Confidence-level display wording and whether confidence is user-facing at all.** Per `PHASE2_SCORING_SPEC.md` §27 item 3; see §9.4.
3. **Wording for the structurally-non-scorable state.** Per `PHASE2_SCORING_SPEC.md` §27 item 4; see §9.3.
4. **Wording for the insufficient-evidence state.** Per `PHASE2_SCORING_SPEC.md` §16, §27 item 2; see §9.3.
5. **Exact evidence-category labels** ("Original Photo" / "Analysis Crop" / "Analysis Annotation" / "AI-Generated Simulation" or equivalents). Per `PHASE2_REPORT_DESIGN_SPEC.md` §11.1, §26 item 7; see §12.3.
6. **Pre-payment visual-evidence visibility.** Carried forward unresolved from `PHASE2_API_SPEC.md` §22.1 and `PHASE2_REPORT_DESIGN_SPEC.md` §14.1, §26 item 5; see §26.1. This document follows the same conservative posture and does not resolve it more permissively.
7. **Exact Before/After disclosure copy** (beyond the substance required in §20.3–§20.4). Belongs to legal/product sign-off, consistent with `REPORT_TEMPLATE.md` §5.2's existing treatment of the standing disclaimer's exact wording.

None of the above reopen any already-✅-confirmed decision (the eleven feature areas, the seven poses, the questionnaire, score meaning, payment-visibility boundaries for score/chart/Before-After, or the non-clinical recommendation boundary all remain fixed per §0–§4).

### 🔵 Proposed / Optional (not required unless authoritatively confirmed)

8. **Recommendation-level confidence/certainty indicator.** No upstream document defines one (§19.6). Any such indicator remains optional/proposed, not a requirement of this document, unless and until an authoritative upstream document defines it — at which point it must be treated as distinct from feature scoring confidence, never derived from it.
9. **Inline original-image rendering per feature section.** Whether, and how many, original pose images are rendered inline within a given feature section (as opposed to referenced narratively) is a `PHASE2_REPORT_DESIGN_SPEC.md` presentation choice (§13.2 field E, §13.4), not a content-layer requirement of this document.

---

## 31. Future Document Relationship

```
PHASE2_REPORT_DESIGN_SPEC.md    = visual/UX presentation
PHASE2_REPORT_TEMPLATE.md       = content/narrative structure   (this document)
PHASE2_REPORT_DATA_MAPPING.md   = exact source/field mapping     (future)
PHASE2_SCORING_SPEC.md          = deterministic scoring methodology
PHASE2_API_SPEC.md              = external/client-facing data contract
```

- **`PHASE2_REPORT_DESIGN_SPEC.md`** defines what the report looks like and how information is visually presented; this document does not redesign it (§4).
- **`PHASE2_REPORT_TEMPLATE.md`** (this document) defines what content each report section contains, its structure, and the rules governing AI-generated narrative — including the exact label/badge copy intentionally left open by the design spec (§30 items 3–5, 7).
- **`PHASE2_REPORT_DATA_MAPPING.md`** (future, not created by this document) will define the field-path wiring from `PHASE2_API_SPEC.md`'s response shapes into the content responsibilities defined here — e.g., which exact JSON path populates the "Detailed findings" content slot in §13.2 field D. This document deliberately stops at conceptual data sources ("AI-generated," "questionnaire," "scoring-engine output") rather than exact field paths, mirroring `REPORT_TEMPLATE.md` §1.4's own stated boundary with its future data-mapping counterpart.

These documents must not duplicate each other's responsibilities.

---

## 32. Final Validation

- [x] Exactly 11 feature areas remain (§4, §13.1).
- [x] Exactly 7 poses remain (§11.2, §13.3).
- [x] Questionnaire remains unchanged (§22.1).
- [x] All feature sections remain present, always (§13.4, §24, §28).
- [x] Score ≠ confidence, throughout (§9.1).
- [x] Score:null ≠ 0, throughout (§9.2).
- [x] The LLM never calculates scores (§8.3, §25.2).
- [x] The radar chart never calculates scores (§10.3).
- [x] The radar chart does not require fabricated numeric axes for features lacking authoritative scoring — its content scope is the feature areas with available numeric scoring, not all eleven (§10.2).
- [x] No fabricated measurements (§24.2).
- [x] No fabricated evidence (§24.2, §18.3).
- [x] Evidence traceability is mandatory; inline original-image rendering per feature section is not incorrectly made mandatory (§13.2 field E, §13.4, §28, §30 item 9).
- [x] No beauty/attractiveness scoring or framing (§9.5, §23.2).
- [x] Recommendations remain general/cosmetic (§19).
- [x] Recommendations are never fabricated as filler merely to occupy a template slot (§19.5).
- [x] Recommendation confidence/certainty is not derived from feature scoring confidence, and no new Phase 2 recommendation-confidence concept is introduced without authoritative support (§19.6).
- [x] Questionnaire personalization does not become measurement/scoring logic, and this document does not assert exact questionnaire-prioritization mechanics beyond authoritative sources (§22.2–§22.4).
- [x] No medical/clinical/surgical framing anywhere, including Before/After (§19.3, §20.4).
- [x] Before/After remains selective, never forced (§20.1).
- [x] Generated images remain clearly labelled as simulated (§12.1, §20.3).
- [x] A Before/After failure never fails the report or implies analysis failure (§20.4).
- [x] Derived evidence remains optional, never a precondition for a complete section (§18.2–§18.3).
- [x] Original/derived/generated evidence remain content-distinct (§12).
- [x] Locked content never leaks detailed analysis (§26.3).
- [x] Legacy Phase 1 reports remain content-compatible (§27).
- [x] No implementation detail has been introduced (§2).
- [x] No API/database schema has been invented — only already-confirmed field names are referenced (§29).
- [x] No other project document has been modified.

---

*This document is a content/narrative-structure specification only. It does not implement report generation, PDF generation, frontend components, or application code, and does not modify any database, API, architecture, scoring, or Phase 1 report document, nor `PHASE2_REPORT_DESIGN_SPEC.md`. It is subordinate in authority to `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, `PHASE2_PRD.md`, `PHASE2_SCORING_SPEC.md`, `PHASE2_ARCHITECTURE.md`, `PHASE2_DATABASE.md`, `PHASE2_API_SPEC.md`, and `PHASE2_REPORT_DESIGN_SPEC.md`.*
