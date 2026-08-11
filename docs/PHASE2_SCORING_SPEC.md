# PHASE2_SCORING_SPEC.md
### AI Facial Analysis Platform — Phase 2 Scoring Methodology Specification

**Status:** Draft specification — design/conceptual only, not yet implemented
**Legend:** ✅ Confirmed (from upstream documents) · 🔵 Proposed (candidate design, not yet approved) · 🔴 TBD — REQUIRES RESEARCH / VALIDATION or REQUIRES PRODUCT CONFIRMATION

---

## 1. Document Purpose

This document defines the **conceptual scoring methodology** for Phase 2 of the AI Facial Analysis Platform: how an overall facial-analysis score and appropriate feature-level scores are derived from seven-pose visual evidence in a way that is explainable, deterministic where practical, reproducible, versionable, evidence-based, non-clinical, and feature-appropriate. All eleven report feature areas remain mandatory report sections; numeric feature scoring is provided only where a feature has a validated, explainable, reproducible methodology and sufficient evidence (§12, §16).

This document does **not**:
- Implement scoring code
- Modify application code
- Modify database schemas, tables, or Prisma/SQL models
- Modify API contracts or endpoints
- Modify system architecture
- Modify any existing Phase 1 or Phase 2 documentation

It produces exactly one artifact: `docs/PHASE2_SCORING_SPEC.md`.

---

## 2. Authority and Source Documents

This specification is subordinate to, and must not contradict or reopen, the following documents, in this authority order:

1. `PHASE2_REQUIREMENTS_ANALYSIS.md` — finalized Phase 2 requirements baseline (highest authority)
2. `PHASE2_BRD.md` — Phase 2 business requirements
3. `PHASE2_PRD.md` — Phase 2 product requirements
4. `PHASE2_SCORING_SPEC.md` — this document (subordinate to all of the above)

Phase 1 documentation (`ARCHITECTURE.md`, `DATABASE.md`) is consulted only to understand the existing deterministic CV pipeline (MediaPipe + OpenCV) and the existing measurement/content model, as background for what is realistically implementable — not as a source of new product requirements.

Where this document is silent or uncertain, it defers upward rather than inventing an answer.

---

## 3. Scope

**In scope:**
- Conceptual scoring pipeline (stages, and which are deterministic vs. AI-assisted)
- Candidate measurement categories and their feasibility from seven 2D poses
- Feature-appropriate scoring framework for all eleven feature areas
- Normalization approach (conceptual)
- Overall-score aggregation approach (conceptual)
- Confidence/reliability model
- Missing/unreliable-signal handling
- Questionnaire-to-scoring boundary (interpretation vs. measurement)
- LLM responsibility boundary for scoring
- Fairness/bias considerations
- Versioning and reproducibility model
- Score explainability requirements
- Radar/harmony chart conceptual data needs
- Before/After-to-scoring independence
- Research/validation register and open decisions

**Out of scope (explicitly deferred, not defined here):**
- Final numeric formulas, thresholds, or weights not already supported by approved documentation
- Database schema, SQL/Prisma models, API schemas
- Specific AI/ML/LLM model or provider selection
- CV algorithm implementation details
- UI/visual styling of the radar/harmony chart
- Any change to the eleven feature areas, the seven poses, or the twenty-three-question questionnaire

---

## 4. Confirmed Product Decisions (Carried Forward, Not Reopened)

The following are ✅ already confirmed upstream and are treated as fixed constraints on this specification:

| # | Confirmed decision | Source |
|---|---|---|
| 1 | Exactly seven poses: Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head | PHASE2_REQUIREMENTS_ANALYSIS.md §6 |
| 2 | Exactly eleven report feature areas: Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears | PHASE2_REQUIREMENTS_ANALYSIS.md §3, §8 |
| 3 | The 23-question questionnaire is unchanged in Phase 2 | PHASE2_REQUIREMENTS_ANALYSIS.md §4 (P2-09) |
| 4 | Phase 2 includes numeric scoring: overall + feature-level, with a visual (radar/harmony) representation | PHASE2_REQUIREMENTS_ANALYSIS.md §11 (P2-11) |
| 5 | Overall score meaning: a combination of facial harmony, symmetry, proportions, and feature balance, in neutral non-clinical framing | PHASE2_REQUIREMENTS_ANALYSIS.md §11; PHASE2_PRD.md §15 |
| 6 | Overall score must **not** be labelled/described as Beauty, Attractiveness, Golden Ratio, Medical, or Health Score | PHASE2_REQUIREMENTS_ANALYSIS.md §11; PHASE2_PRD.md §15 |
| 7 | Feature-level scoring is feature-appropriate, not identical across all eleven areas | PHASE2_REQUIREMENTS_ANALYSIS.md §11; PHASE2_PRD.md §15 |
| 8 | Overall score may be shown pre-payment; feature-level scores locked until payment | PHASE2_REQUIREMENTS_ANALYSIS.md §11; PHASE2_PRD.md §15 |
| 9 | Radar/harmony chart shown only as locked/blurred preview pre-payment; full chart post-payment | PHASE2_REQUIREMENTS_ANALYSIS.md §11; PHASE2_PRD.md §15, §21.17–21.18 |
| 10 | AI Before/After generation is a separate, selective capability; must not influence scoring | PHASE2_REQUIREMENTS_ANALYSIS.md §12 |
| 11 | All new surfaces (including scoring) must remain strictly non-clinical | PHASE2_REQUIREMENTS_ANALYSIS.md §13; PHASE2_PRD.md §15, P2-FR-019 |
| 12 | No scoring formula, weighting scheme, or reference baseline is defined or implied by any upstream document | PHASE2_REQUIREMENTS_ANALYSIS.md §11; PHASE2_PRD.md §15, §29 |
| 13 | Once analysis begins, the seven-pose capture set is immutable for that analysis | PHASE2_REQUIREMENTS_ANALYSIS.md §6 |

This specification treats all thirteen as fixed and does not reinterpret or expand them.

---

## 5. Scoring Principles

The scoring system is designed around the following principles, directly reflecting the task's design constraints:

1. **Evidence-based.** Scores derive from structured, measurable evidence extracted from the seven validated poses wherever technically feasible — not from an LLM being asked to rate a face.
2. **Deterministic where practical.** Numeric score generation prefers deterministic computation (geometry, image-derived signals) over generative/LLM judgment.
3. **Explainable.** Every score must be traceable to the observations that produced it.
4. **Reproducible.** The same evidence, measured the same way, under the same methodology version, should produce materially the same score.
5. **Versionable.** Every score is tagged with the scoring methodology version that produced it.
6. **Feature-appropriate.** Not every feature is scored with the same formula or the same category of signal.
7. **Non-clinical.** Scoring never expresses or implies medical, diagnostic, or health judgment.
8. **Bias-aware.** The system avoids treating any single demographic morphology, skin tone, or hair type as a scoring disadvantage, and avoids inventing "ideal face" targets.
9. **Anti-hallucination.** Where the evidence needed to define a formula, threshold, or reference value does not exist in approved documentation, this specification says so explicitly (🔴 TBD) rather than inventing it.
10. **Graceful degradation.** Missing or unreliable evidence reduces confidence and, where necessary, narrows what is scored — it does not produce fabricated measurements.

---

## 6. Scoring Terminology

| Term | Definition |
|---|---|
| **Measurement** | A deterministic, geometry- or image-derived observation extracted from one or more pose images (e.g., a distance, ratio, angle, or bilateral difference). |
| **Signal** | A measurement (or set of measurements) that has been identified as relevant evidence for a specific feature score. |
| **Normalization** | The conceptual process of converting a raw measurement into a bounded, comparable value suitable for scoring. |
| **Feature Score** | A single feature-appropriate numeric value for one of the eleven report feature areas, derived from that feature's relevant signals. |
| **Overall Score** | A single numeric value representing facial harmony, symmetry, proportions, and feature balance across the analyzed face, aggregated from feature-level evidence. |
| **Confidence** | A separate reliability indicator (not a score) describing how trustworthy a given score is, based on evidence quality and completeness. |
| **Interpretation / Personalization** | Non-measurement content — narrative explanation, prioritization, or recommendation framing — that may be influenced by questionnaire answers. Never the score itself. |
| **Scoring Version** | An identifier tagging the methodology, normalization approach, and (once defined) weighting used to produce a given score, for traceability and reproducibility. |

---

## 7. Seven-Pose Evidence Model

The seven confirmed poses are treated as a single combined evidence set per analysis, consistent with `PHASE2_REQUIREMENTS_ANALYSIS.md` §9. For scoring purposes, each pose contributes differently depending on the feature being scored:

| Pose | Primary scoring contribution (conceptual) |
|---|---|
| **Front Face** | Baseline frontal geometry; bilateral (left/right) symmetry comparison; most features have at least a partial frontal signal |
| **Left Profile** | Profile-dependent geometry for one side (nose projection, jaw angle, chin projection, neck-jaw transition, ear visibility) |
| **Right Profile** | Same as Left Profile, opposite side — enables bilateral profile comparison |
| **Left 45°** | Intermediate depth cues (brow projection, cheekbone/zygomatic contour, one side) not available frontally or in full profile |
| **Right 45°** | Same as Left 45°, opposite side |
| **Smile** | Dynamic evidence for features whose appearance changes under expression (lips, eyes/lid behavior); generally a secondary, not primary, signal source |
| **Top of Head** | Crown/hair-coverage visibility not available from any other pose; primarily relevant to Hair |

🔵 **Proposed general rule:** A feature's score should be computed only from poses that are relevant to that feature per the traceability model below, not from all seven poses uniformly. This mirrors the Phase 1 requirements-level traceability baseline (`PHASE2_REQUIREMENTS_ANALYSIS.md` §8) but is restated here for scoring rather than narrative purposes.

**Measurement vs. Interpretation (mandatory distinction):** A pose image contributes a *measurement* only through deterministic geometric/image processing. Questionnaire answers never alter what a pose image measures; they may only affect how a measurement or score is *explained* (§17).

---

## 8. Scoring Pipeline

🔵 **Proposed conceptual pipeline:**

```
Seven Validated Pose Images  [confirmed input — from Phase 2 capture requirements]
        ↓
Landmark / Visual Measurement Extraction        — DETERMINISTIC
        ↓
Measurement Quality / Confidence Assessment     — DETERMINISTIC
        ↓
Per-Feature Signal Selection                    — DETERMINISTIC
        ↓
Signal Normalization                            — DETERMINISTIC
        ↓
Feature Score Computation                       — DETERMINISTIC (🔴 formula TBD)
        ↓
Feature Confidence Computation                  — DETERMINISTIC
        ↓
Overall Score Aggregation                       — DETERMINISTIC (🔴 aggregation weights TBD)
        ↓
Overall Confidence Computation                  — DETERMINISTIC
        ↓
LLM Explanation / Report Narrative Generation    — AI / LLM (explanatory only, not score-generating)
```

**Stage classification:**

| Stage | Classification | Rationale |
|---|---|---|
| Landmark/visual measurement extraction | DETERMINISTIC | Same input image(s) → same geometric output, consistent with the existing Phase 1 CV-layer design (`ARCHITECTURE.md` §4.5, §6) |
| Measurement quality/confidence assessment | DETERMINISTIC | Derived from image/landmark quality signals, not generative judgment |
| Per-feature signal selection | DETERMINISTIC | A fixed mapping (§12) of which measurements feed which feature, not a generative choice |
| Signal normalization | DETERMINISTIC | A defined (once approved) mathematical transform, not a judgment call |
| Feature score computation | DETERMINISTIC | Computed from normalized signals via an approved formula — **the formula itself is 🔴 TBD (§26)**, but the computation method, once approved, must not be an LLM guess |
| Feature/overall confidence computation | DETERMINISTIC | Derived from measurable quality/coverage signals (§15) |
| Overall score aggregation | DETERMINISTIC | Combines feature scores via an approved aggregation strategy — **weights are 🔴 TBD (§13)** |
| LLM explanation/narrative | AI / LLM | Consistent with the existing separation of deterministic CV from generative interpretation (`ARCHITECTURE.md` §3, §6); the LLM explains, it does not (re)generate the numeric score (§18) |

This pipeline is a refinement, not a replacement, of the pipeline sketch already implied in the task description; no stage has been added that changes deterministic/AI boundaries beyond what is described above.

---

## 9. Measurement Categories

Candidate measurement categories, evaluated for realistic feasibility from seven ordinary 2D photographs (no 3D scanning, no depth sensor, no controlled studio conditions assumed).

**Feasibility legend for this section** (refined to avoid generalizing Phase 1's existing frontal-photo capability to Phase 2's new poses):

- **ESTABLISHED IN PHASE 1** — already implemented and functioning today, specifically for Phase 1's single frontal photo. This label reflects proven capability for that frontal case only; it does **not** by itself establish feasibility for the same measurement *type* applied to Phase 2's other poses (profile, 45°, smile, top-of-head) or across poses — those extensions are assessed independently below, not inherited automatically.
- **LIKELY FEASIBLE FOR PHASE 2** — technically plausible given the existing CV stack (MediaPipe/OpenCV) and the nature of the new pose(s) involved, but not yet implemented or validated for Phase 2's pose set.
- **REQUIRES PHASE 2 VALIDATION** — feasibility or achievable precision is genuinely uncertain and depends on empirical testing before it can be relied upon for scoring.
- **NOT RECOMMENDED** — should not be pursued as a scoring input, regardless of technical possibility.

| Category | Description | Feasibility |
|---|---|---|
| Landmark distances (2D, single pose) | Euclidean distance between two detected landmarks within one image | ✅ **ESTABLISHED IN PHASE 1** for a single frontal image — this is exactly what the existing Phase 1 MediaPipe/OpenCV layer already does (`ARCHITECTURE.md` §4.5). Applying the same technique to a non-frontal pose (profile, 45°, smile, top-of-head) is a separate case: 🔵 **LIKELY FEASIBLE FOR PHASE 2**, since the underlying landmark-distance technique is unchanged, but it has not been implemented or validated against these new poses. |
| Normalized/relative distances (face-relative, single pose) | A distance expressed as a ratio of another in-image reference distance (e.g., inter-ocular distance as a scale reference) | ✅ **ESTABLISHED IN PHASE 1** for a single frontal image — a standard technique already in use for removing camera-distance/scale variance within that image. Applying the same technique to non-frontal poses is 🔵 **LIKELY FEASIBLE FOR PHASE 2**, not automatically established. |
| Angles (2D, single pose) | Angle formed by three landmarks within one image (e.g., a jaw angle approximation from a profile image) | 🔵 **LIKELY FEASIBLE FOR PHASE 2** — feasible in principle from MediaPipe/OpenCV landmark output on a profile or 45° image, but not part of Phase 1's existing frontal-only measurement set; exact achievable precision is 🔴 **REQUIRES PHASE 2 VALIDATION**. |
| Bilateral (left/right) differences | Comparing a measurement computed from the left side of the face against the corresponding right-side measurement | Within a single frontal image (Front Face-only bilateral symmetry), this extends directly from ✅ **ESTABLISHED IN PHASE 1** landmark-distance/normalization techniques and is 🔵 **LIKELY FEASIBLE FOR PHASE 2** once applied to bilateral comparison specifically. Using a *cross-pose* pair (e.g., Left Profile vs. Right Profile, or Left 45° vs. Right 45°) as the bilateral comparison is a materially different, new case — requires the two separate images to be reasonably comparable in camera distance/angle — and is 🔴 **REQUIRES PHASE 2 VALIDATION**, not established or automatically likely. |
| Profile projection relationships | A projection/protrusion-style relationship inferred from a single profile image (e.g., relative nasal or chin projection along the profile silhouette) | 🔵 **LIKELY FEASIBLE FOR PHASE 2** as a 2D silhouette-relative measure — this is a net-new measurement category with no Phase 1 precedent (Phase 1 had no profile photo); **not** a true 3D projection measurement and must not be described as 3D-precise. Achievable precision is 🔴 **REQUIRES PHASE 2 VALIDATION**. |
| Cross-pose / multi-view fusion measurements | A measurement that combines evidence from two or more poses (e.g., front + 45° for a single feature) into one fused signal | 🔴 **REQUIRES PHASE 2 VALIDATION** — this is exactly the "multi-view measurement fusion approach," which `PHASE2_REQUIREMENTS_ANALYSIS.md` §9 and §19 explicitly leaves as an open technical design decision; no fusion algorithm is assumed here, and no Phase 1 precedent exists (Phase 1 had only one pose to fuse). |
| Facial-region proportion ratios (within one image) | A ratio between two facial-region measurements within the same image (e.g., a feature's width relative to overall face width in the same photo) | ✅ **ESTABLISHED IN PHASE 1** for a single frontal image, same basis as normalized distances above. Applying the same technique within a non-frontal single image (e.g., a profile-internal ratio) is 🔵 **LIKELY FEASIBLE FOR PHASE 2**, not automatically established. |
| Contour/boundary relationships | Measurements derived from a detected contour or boundary line (e.g., jawline contour shape, hairline contour for crown coverage from Top of Head) | Not part of Phase 1's existing measurement set. 🔵 **LIKELY FEASIBLE FOR PHASE 2** where OpenCV contour detection is expected to be reliable (e.g., jawline, hairline); reliability varies by hair occlusion, lighting, and image quality, and precision is 🔴 **REQUIRES PHASE 2 VALIDATION** per feature. |
| Image-derived appearance/presentation signals (non-geometric) | Signals not based on landmark geometry — e.g., skin texture/tone uniformity indicators, hair density/coverage indicators derived from pixel-level analysis rather than landmark distance | 🔴 **REQUIRES PHASE 2 VALIDATION** — technically plausible via classical image processing (OpenCV) but materially more sensitive to lighting, camera, and image-compression variation than landmark geometry, and not part of Phase 1's existing frontal-only measurement set; must not be assumed reliable without empirical testing. |
| True 3D surface/volume measurement | Any measurement implying true 3D depth, volume, or surface curvature | ❌ **NOT RECOMMENDED** — ordinary 2D photographs from consumer cameras do not support genuine 3D reconstruction; any measurement of this kind would overstate precision the input data cannot support. |
| Population-normed / demographic reference measurement | A measurement expressed relative to a population or demographic "norm" or "ideal" | ❌ **NOT RECOMMENDED** — explicitly excluded; `PHASE2_REQUIREMENTS_ANALYSIS.md` §21 lists normative/population-comparison measurements as ❌ Not in scope, and the task instructions prohibit inventing demographic norms or "ideal face" values. |

**Important clarification (why this legend was refined):** Phase 1 proves feasibility only for measurements already implemented and running against a single frontal photo. It does not, by itself, prove production-level feasibility or accuracy for the same measurement type applied to profile, 45°, smile, or top-of-head poses, nor for any cross-pose comparison — each of those is assessed on its own merits above rather than inherited from Phase 1's frontal-only track record.

---

## 10. Measurement Reliability

Reliability of any measurement depends on factors that must be assessed per-image and per-measurement rather than assumed uniform:

- **Landmark detection confidence** — MediaPipe's own per-landmark confidence/visibility output (where available) is a direct, deterministic reliability signal.
- **Image quality** — Phase 2's confirmed image-quality validation (sharpness, lighting, framing, obstruction — `PHASE2_REQUIREMENTS_ANALYSIS.md` §7) is a pre-condition for a pose being usable at all, but passing that gate does not guarantee high-precision measurement; a technically "valid" image can still yield a lower-confidence measurement.
- **Pose angle consistency** — whether a pose image actually matches the expected angle for its slot closely enough for the geometry assumed by a given measurement to hold. Exact tolerance is 🔴 REQUIRES VALIDATION (already flagged as open in `PHASE2_REQUIREMENTS_ANALYSIS.md` §19: "Pose-angle tolerance thresholds").
- **Cross-view agreement** — where a feature can be estimated from more than one pose, whether those estimates agree within a reasonable range; large disagreement should lower confidence rather than being silently averaged away.
- **Occlusion** — hair over the ears/forehead, facial hair over the jaw/chin/lips, or eyewear can materially reduce reliability for the affected feature's measurements.

🔵 **Proposed principle:** every measurement should be accompanied by a reliability indicator, and every score derived from that measurement should inherit a corresponding confidence effect (§15). No measurement should be treated as equally reliable regardless of these factors.

---

## 11. Normalization Strategy

🔵 **Proposed conceptual approach** (no formula fixed):

- **Face-relative normalization.** Raw distances/dimensions are expressed relative to an in-image reference (e.g., a stable overall face measurement from the same pose) before being used as a signal, so that camera distance and image scale do not distort the signal. This is standard practice and does not require an external reference dataset.
- **Bilateral-difference normalization.** Left/right differences are expressed as a proportion of the corresponding average or reference measurement, rather than as an absolute pixel/unit difference, so that symmetry signals are comparable across faces of different sizes.
- **Bounded transformation.** Once a normalized measurement or difference is computed, it is mapped into a bounded range (conceptually, something like 0–1) before contributing to a feature score, so that no single extreme measurement can dominate a score unpredictably. The exact mapping function is 🔴 TBD — REQUIRES RESEARCH/VALIDATION.
- **Measurement-quality weighting.** A lower-reliability signal (per §10) should contribute less to a feature score than a higher-reliability signal of the same conceptual type, rather than being weighted identically. The exact weighting mechanism is 🔴 TBD.

**Explicitly excluded from normalization:**
- 🔴/❌ No demographic or population reference norms (age, sex, ethnicity, or otherwise) are used as a normalization baseline.
- 🔴/❌ No "ideal face" target values are used.
- 🔴/❌ No Golden Ratio (or other unsupported aesthetic-ratio) targets are used as a scoring reference.

Any reference range that *would* require a validated dataset, published research, domain-expert input, or empirical calibration to define responsibly is marked below as REQUIRES RESEARCH / VALIDATION rather than being invented (see §26 Research/Validation Register).

---

## 12. Feature-Level Scoring Framework

Each of the eleven confirmed feature areas is documented below using the structure: relevant poses, candidate signals, signal type, reliability considerations, bilateral applicability, multi-view requirement, questionnaire-interpretation notes, normalization approach, candidate scoring dimensions, confidence handling, and research/validation needs.

Per §4, no feature's scoring dimensions are described using disallowed framing (beauty, attractiveness, golden ratio, medical, or health).

**Report Feature vs. Numerically Scorable Feature.** All eleven feature areas below remain mandatory **report** sections — every analysis includes written/visual analysis content for all eleven, unchanged from the confirmed scope (§4). This is distinct from whether a feature is a **numerically scorable** feature: a numeric feature score is provided only where the feature has a validated, explainable, reproducible scoring methodology and sufficient supporting evidence (§16, §26). A feature that currently lacks a validated methodology remains fully present in the report with qualitative analysis; its numeric score is marked unavailable/insufficient evidence rather than fabricated, and it is excluded from overall-score aggregation (§13) and from the radar/harmony chart's numeric data (§20) until validated. No placeholder or arbitrary numeric score is ever generated merely to populate all eleven positions in a score list or chart. Hair, Skin, and Ears are flagged below as the features currently most likely to require this treatment, based on the measurement-category feasibility assessment in §9 — validation work (§26) may show that others need it too, or that these three are ultimately supportable; this document does not prejudge the outcome either way.

### 12.1 Hair

- **Relevant poses:** Front Face (primary), Top of Head (primary — net-new capability per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8)
- **Candidate signals:**
  - Crown/coverage presentation indicators from Top of Head (appearance-based, not geometric)
  - Hairline contour/position relative to the forehead from Front Face (contour-based)
  - General hair presentation/styling indicators from Front Face (appearance-based)
- **Signal type:** Primarily appearance-based/contour-based; not a symmetry/proportion-geometry feature in the way Nose or Jaw are.
- **Reliability considerations:** Highly sensitive to lighting, hair color/texture, hairstyle on the day of capture, and image compression. Contour detection reliability for hairline/crown boundaries is 🔴 REQUIRES VALIDATION.
- **Bilateral comparison applicable:** 🔵 Partially — left/right hairline symmetry from Front Face is plausible; crown coverage from Top of Head is not inherently a left/right bilateral concept.
- **Multi-view evidence required:** Yes — Front Face alone (Phase 1's baseline) cannot assess crown coverage; Top of Head is required for that dimension, consistent with the confirmed Phase 2 improvement (`PHASE2_REQUIREMENTS_ANALYSIS.md` §8).
- **Questionnaire interpretation notes:** Hair-related questionnaire answers (if any exist in the unchanged 23-question set) may inform *narrative* framing (e.g., styling recommendations) but must not alter the underlying coverage/presentation measurement itself.
- **Normalization approach:** 🔴 REQUIRES RESEARCH/VALIDATION — appearance-based signals in this category do not have an obvious face-relative geometric normalization; a validated approach for hair-presentation signals must be defined before implementation.
- **Candidate scoring dimensions:** presentation/coverage-appropriateness, hairline symmetry (where measurable) — both framed as appearance-analysis observations, not aesthetic judgment.
- **Confidence handling:** Confidence should be materially reduced when Top of Head image quality is marginal or hair fully obscures the crown/hairline in a way that prevents contour detection.
- **Research/validation required:** Contour-detection reliability for hairline/crown boundaries; normalization approach for appearance-based (non-geometric) signals; whether any hair scoring dimension can be made feature-appropriate without relying on subjective style judgment. **Report Feature vs. Numerically Scorable Feature:** Hair is flagged as a candidate for the numeric-score-unavailable state (§12 intro, §16) — it remains a mandatory report section with qualitative analysis regardless of whether a validated numeric score is ultimately supportable.

### 12.2 Brows

- **Relevant poses:** Front Face (primary), Left 45° and Right 45° (secondary — depth/arch projection, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8)
- **Candidate signals:**
  - Brow position relative to the eye (landmark distance, Front Face)
  - Bilateral brow-height/shape difference (Front Face)
  - Brow arch/projection depth cues (45° views) — geometric, but depth-from-2D-angle is inherently approximate
- **Signal type:** Geometric (landmark-based), with a depth-approximation component from the 45° views.
- **Reliability considerations:** Brow measurement can be affected by grooming (shaping, tinting) and by hair covering part of the brow; 45°-derived depth/projection cues are 🔴 REQUIRES VALIDATION for achievable precision.
- **Bilateral comparison applicable:** ✅ Yes — left/right brow symmetry from Front Face is a standard bilateral comparison.
- **Multi-view evidence required:** 🔵 Recommended but not strictly required — Front Face alone can support a baseline signal; 45° views add the arch/projection dimension confirmed as a Phase 2 improvement.
- **Questionnaire interpretation notes:** Any questionnaire answers about grooming/preferences may inform recommendation narrative only, never the geometric measurement.
- **Normalization approach:** Face-relative normalization (brow position/height relative to a stable in-image reference such as eye or overall face height); bilateral-difference normalization for symmetry.
- **Candidate scoring dimensions:** brow symmetry, brow-to-eye positional balance, arch/projection consistency (where 45°-derived signal reliability supports it).
- **Confidence handling:** Reduce confidence when brow occlusion (hair, heavy styling) is detected or when 45°-derived projection signal disagrees materially with Front Face-derived signal.
- **Research/validation required:** Achievable precision of angle/projection estimation from 45° 2D images; whether occlusion detection can reliably flag brow-covering hair.

### 12.3 Eyes

- **Relevant poses:** Front Face (primary), Left 45°/Right 45° (secondary depth cues), Smile (secondary dynamic evidence — per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8)
- **Candidate signals:**
  - Inter-ocular distance and eye-width ratios (Front Face, landmark-based)
  - Bilateral eye-size/position difference (Front Face)
  - Eyelid/eye-opening behavior under expression (Smile vs. Front Face — dynamic, secondary)
- **Signal type:** Primarily geometric/landmark-based; the Smile-derived dynamic signal is a secondary, appearance-based supplement.
- **Reliability considerations:** Eye landmark detection is generally one of the more reliable MediaPipe outputs; the Smile-derived dynamic comparison is more sensitive to natural variation between capture attempts and is 🔴 REQUIRES VALIDATION as a scoring input (vs. narrative-only use).
- **Bilateral comparison applicable:** ✅ Yes — core signal is left/right eye symmetry and positional balance.
- **Multi-view evidence required:** 🔵 Recommended, not strictly required — Front Face supports a baseline signal consistent with Phase 1's prior single-photo capability; 45°/Smile add the Phase 2-confirmed improvement.
- **Questionnaire interpretation notes:** No questionnaire answer should alter eye geometry measurements; questionnaire context may affect narrative framing only.
- **Normalization approach:** Face-relative normalization (eye dimensions relative to inter-ocular distance or face width); bilateral-difference normalization for symmetry.
- **Candidate scoring dimensions:** eye symmetry, positional balance relative to face midline, proportional relationship to face width.
- **Confidence handling:** Reduce confidence when eyewear, heavy eye makeup, or partial occlusion is detected, or when Smile-derived and Front-Face-derived signals disagree beyond a reasonable range (exact range 🔴 TBD).
- **Research/validation required:** Whether Smile-derived dynamic evidence should feed the numeric score at all, or remain narrative-only (given natural expression variability); occlusion detection reliability.

### 12.4 Nose

- **Relevant poses:** Front Face, Left Profile, Right Profile (primary — profile is the primary improvement per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8), Left 45°/Right 45° (secondary)
- **Candidate signals:**
  - Nasal width relative to face width (Front Face)
  - Nasal projection/profile-silhouette relationship (Left/Right Profile — 2D silhouette-relative, not true 3D)
  - Bilateral profile comparison (Left Profile vs. Right Profile) for projection consistency
- **Signal type:** Geometric; profile-derived projection signal is a 2D approximation, explicitly not a 3D measurement.
- **Reliability considerations:** This is the feature area most clearly enabled by the seven-pose model versus Phase 1's single frontal photo, per the confirmed BRD business rationale (`PHASE2_BRD.md` §4). Profile silhouette detection reliability depends on head-turn accuracy and image quality; exact achievable precision is 🔴 REQUIRES VALIDATION.
- **Bilateral comparison applicable:** ✅ Yes, but unusually — bilateral comparison here means comparing the Left Profile-derived and Right Profile-derived projection estimates against each other, rather than a single-image left/right split as with Eyes/Brows.
- **Multi-view evidence required:** ✅ Yes — profile views are necessary for the projection dimension; this is explicitly the primary confirmed Phase 2 improvement for this feature.
- **Questionnaire interpretation notes:** No questionnaire answer alters nasal geometry; questionnaire context may inform narrative/recommendation framing only.
- **Normalization approach:** Face-relative normalization (width relative to face width from Front Face); profile-silhouette normalization for projection (method 🔴 REQUIRES RESEARCH/VALIDATION).
- **Candidate scoring dimensions:** proportional width balance, profile-projection consistency between the two profile-derived estimates, overall proportional relationship to the rest of the face.
- **Confidence handling:** Reduce confidence when Left/Right Profile-derived estimates diverge significantly, or when profile pose-angle validation (§10) indicates a marginal head-turn angle.
- **Research/validation required:** 2D-silhouette projection estimation method and its precision; profile pose-angle tolerance; cross-profile fusion approach.

### 12.5 Cheeks

- **Relevant poses:** Front Face, Left 45°/Right 45° (primary — zygomatic/cheekbone projection and contour depth, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8)
- **Candidate signals:**
  - Cheekbone width relative to face width (Front Face)
  - Zygomatic contour/projection cues (45° views — depth-approximation)
  - Bilateral cheek contour comparison (Left 45° vs. Right 45°)
- **Signal type:** Geometric, with a contour/depth-approximation component from the 45° views.
- **Reliability considerations:** Contour-based projection cues from 2D 45° images are inherently approximate; 🔴 REQUIRES VALIDATION for achievable precision. Lighting/shadow can materially affect perceived contour.
- **Bilateral comparison applicable:** ✅ Yes — comparing Left 45°-derived and Right 45°-derived contour estimates.
- **Multi-view evidence required:** ✅ Yes — 45° views are the primary confirmed improvement for this feature; Front Face alone (Phase 1 baseline) could not assess projection/contour depth.
- **Questionnaire interpretation notes:** No questionnaire answer alters cheek geometry; narrative-only influence permitted.
- **Normalization approach:** Face-relative normalization for width; contour/projection normalization method 🔴 REQUIRES RESEARCH/VALIDATION.
- **Candidate scoring dimensions:** proportional width balance, bilateral contour/projection consistency.
- **Confidence handling:** Reduce confidence when 45°-derived estimates diverge, or lighting/shadow flags are raised by image-quality validation.
- **Research/validation required:** Contour/projection estimation method from 2D 45° images and its precision; lighting-sensitivity mitigation.

### 12.6 Jaw

- **Relevant poses:** Front Face, Left Profile/Right Profile (primary — jawline definition and angle are profile-dependent, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8), Left 45°/Right 45° (secondary)
- **Candidate signals:**
  - Jaw width relative to face width (Front Face)
  - Jaw angle (landmark-angle estimate from Left/Right Profile)
  - Jawline contour definition (contour-based, Profile and 45° views)
  - Bilateral jaw-angle comparison (Left Profile vs. Right Profile)
- **Signal type:** Geometric (angle- and contour-based).
- **Reliability considerations:** Profile-derived angle estimation is one of the categories flagged upstream as an open technical question (measurement fusion, pose tolerance); jawline contour detection reliability is affected by facial hair occlusion.
- **Bilateral comparison applicable:** ✅ Yes — Left Profile vs. Right Profile jaw-angle comparison.
- **Multi-view evidence required:** ✅ Yes — profiles are the primary confirmed improvement for this feature.
- **Questionnaire interpretation notes:** No questionnaire answer alters jaw geometry; narrative-only influence permitted (e.g., facial-hair styling recommendations, if within the confirmed general/cosmetic recommendation boundary).
- **Normalization approach:** Face-relative normalization for width; angle-based normalization for jaw angle (method 🔴 REQUIRES RESEARCH/VALIDATION).
- **Candidate scoring dimensions:** proportional width balance, bilateral jaw-angle consistency, jawline contour definition (where reliably detectable).
- **Confidence handling:** Reduce confidence when facial hair materially occludes the jawline, or when Left/Right Profile angle estimates diverge significantly.
- **Research/validation required:** Jaw-angle estimation method and precision from 2D profile images; facial-hair occlusion detection.

### 12.7 Lips

- **Relevant poses:** Front Face, Smile (primary — dynamic lip behavior), Profile views (secondary — projection, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8)
- **Candidate signals:**
  - Lip width/fullness relative to face width (Front Face)
  - Bilateral lip symmetry (Front Face)
  - Lip behavior/shape under expression (Smile — dynamic, secondary)
  - Lip projection relative to profile silhouette (Profile — secondary)
- **Signal type:** Primarily geometric (Front Face), with dynamic (Smile) and profile-projection (secondary) supplements.
- **Reliability considerations:** Similar caveats as Eyes regarding Smile-derived dynamic evidence — natural expression variability makes this a candidate for narrative-only use pending validation.
- **Bilateral comparison applicable:** ✅ Yes — left/right lip symmetry from Front Face.
- **Multi-view evidence required:** 🔵 Recommended, not strictly required — Front Face supports a baseline; Smile and Profile add the confirmed Phase 2 improvement.
- **Questionnaire interpretation notes:** No questionnaire answer alters lip geometry; narrative-only influence permitted.
- **Normalization approach:** Face-relative normalization (width/fullness relative to face width); bilateral-difference normalization for symmetry.
- **Candidate scoring dimensions:** lip symmetry, proportional relationship to face width, projection consistency (where profile-derived signal reliability supports it).
- **Confidence handling:** Reduce confidence when Smile-derived and Front-Face-derived signals disagree, or when profile-derived projection signal is low-reliability per §10.
- **Research/validation required:** Whether Smile-derived dynamic evidence should feed the numeric score or remain narrative-only; profile-projection estimation precision.

### 12.8 Chin

- **Relevant poses:** Front Face, Left Profile/Right Profile (primary — chin projection is inherently a profile measurement, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8)
- **Candidate signals:**
  - Chin width relative to face width (Front Face)
  - Chin projection relative to profile silhouette (Left/Right Profile — 2D silhouette-relative)
  - Bilateral profile comparison (Left Profile vs. Right Profile) for projection consistency
- **Signal type:** Geometric; profile-derived projection is a 2D approximation, not a true 3D measurement.
- **Reliability considerations:** Shares the same profile-silhouette-estimation caveats as Nose (§12.4); facial hair can occlude chin contour.
- **Bilateral comparison applicable:** ✅ Yes — Left Profile-derived vs. Right Profile-derived projection estimates.
- **Multi-view evidence required:** ✅ Yes — profiles are the primary confirmed improvement for this feature.
- **Questionnaire interpretation notes:** No questionnaire answer alters chin geometry; narrative-only influence permitted.
- **Normalization approach:** Face-relative normalization for width; profile-silhouette normalization for projection (method 🔴 REQUIRES RESEARCH/VALIDATION, shared with Nose).
- **Candidate scoring dimensions:** proportional width balance, profile-projection consistency, proportional relationship to jaw/nose (harmony-style, not an "ideal ratio").
- **Confidence handling:** Reduce confidence when facial hair occludes the chin, or when Left/Right Profile estimates diverge.
- **Research/validation required:** Shared with Nose — 2D-silhouette projection estimation method and precision.

### 12.9 Skin

- **Relevant poses:** Multiple usable facial views (Front Face plus available 45°/Profile views — per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8, multi-angle coverage reduces single-angle lighting/shadow bias)
- **Candidate signals:**
  - Texture/tone uniformity indicators (appearance-based, non-geometric, per-image)
  - Cross-view consistency of the above (comparing indicators across available views to reduce single-angle lighting bias)
- **Signal type:** Appearance-based/image-derived, not landmark-geometry-based. This is explicitly the category the task instructions flag as needing "different appearance/presentation signals" than geometric features.
- **Reliability considerations:** Highly sensitive to lighting, camera sensor/white-balance, compression, and makeup/skincare presentation on the day of capture. This is one of the least deterministic-friendly categories and is 🔴 REQUIRES VALIDATION before being treated as a reliable scoring input at all.
- **Bilateral comparison applicable:** 🔵 Partially — left/right facial-region comparison is possible but is not the primary conceptual axis for skin (unlike Eyes/Brows/Jaw).
- **Multi-view evidence required:** ✅ Yes — the confirmed Phase 2 improvement for Skin is specifically about reducing single-angle bias via multiple views, not adding a new geometric dimension.
- **Questionnaire interpretation notes:** Skincare-related questionnaire answers (if present in the unchanged 23-question set) may inform narrative/recommendation framing only; they must not alter the underlying appearance measurement.
- **Normalization approach:** 🔴 REQUIRES RESEARCH/VALIDATION — no face-relative geometric normalization applies to appearance-based signals; an image-processing-appropriate normalization (e.g., accounting for exposure/white-balance variation) must be defined and validated before implementation.
- **Candidate scoring dimensions:** texture/tone presentation uniformity, cross-view consistency — framed strictly as appearance-analysis, explicitly not a dermatological or health assessment (consistent with the non-clinical boundary, §13/§21).
- **Confidence handling:** Confidence should be materially reduced under inconsistent lighting across views, and this feature should be expected to carry lower baseline confidence than geometric features until its measurement approach is validated.
- **Research/validation required:** Whether any skin appearance signal can be measured reliably enough from consumer 2D photos to score responsibly at all; lighting-normalization approach; explicit confirmation that no dermatological/clinical claim is implied by any candidate signal. **Report Feature vs. Numerically Scorable Feature:** Skin is flagged as a candidate for the numeric-score-unavailable state (§12 intro, §16) — it remains a mandatory report section with qualitative analysis regardless of whether a validated numeric score is ultimately supportable.

### 12.10 Neck

- **Relevant poses:** Front Face, Left Profile/Right Profile (primary — jaw-to-neck transition is a profile-dependent measurement, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8)
- **Candidate signals:**
  - Jaw-to-neck transition angle/contour (Left/Right Profile)
  - Bilateral comparison (Left Profile vs. Right Profile) of the transition
- **Signal type:** Geometric/contour-based.
- **Reliability considerations:** Contour detection at the jaw-neck boundary can be affected by head tilt, clothing/collar occlusion, and lighting/shadow at the throat.
- **Bilateral comparison applicable:** ✅ Yes — Left Profile-derived vs. Right Profile-derived transition estimates.
- **Multi-view evidence required:** ✅ Yes — profiles are the primary confirmed improvement for this feature; it was not assessable in Phase 1's single frontal photo.
- **Questionnaire interpretation notes:** No questionnaire answer alters neck geometry; narrative-only influence permitted.
- **Normalization approach:** Face/profile-relative normalization for the transition contour (method 🔴 REQUIRES RESEARCH/VALIDATION).
- **Candidate scoring dimensions:** jaw-to-neck transition consistency, bilateral consistency between the two profile-derived estimates.
- **Confidence handling:** Reduce confidence when collar/clothing occludes the throat area, or when head-tilt validation (part of pose-angle tolerance, still 🔴 open per `PHASE2_REQUIREMENTS_ANALYSIS.md` §19) indicates a non-neutral head position.
- **Research/validation required:** Contour-detection reliability at the jaw-neck boundary; occlusion detection for collars/clothing.

### 12.11 Ears

- **Relevant poses:** Left Profile, Right Profile (primary and, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §8, the *only* poses — net-new capability not visible in Phase 1's front-only photo)
- **Candidate signals:**
  - Ear visibility/position relative to other profile landmarks (Left/Right Profile)
  - Bilateral ear comparison (Left Profile vs. Right Profile) — position and general proportion, where both ears are visible and unobstructed
- **Signal type:** Geometric, entirely profile-dependent.
- **Reliability considerations:** Ears are frequently partially occluded by hair; occlusion detection is important before any measurement is attempted. This is a genuinely new measurement category for the platform (no Phase 1 precedent), so achievable precision is 🔴 REQUIRES VALIDATION.
- **Bilateral comparison applicable:** ✅ Yes — this is the primary conceptual axis, comparing Left Profile-derived and Right Profile-derived ear position/proportion.
- **Multi-view evidence required:** ✅ Yes by definition — no other pose provides ear evidence.
- **Questionnaire interpretation notes:** No questionnaire answer alters ear geometry; narrative-only influence permitted (this feature likely has limited cosmetic-recommendation relevance, which is a downstream report-content question, not addressed here).
- **Normalization approach:** Profile-relative normalization (method 🔴 REQUIRES RESEARCH/VALIDATION).
- **Candidate scoring dimensions:** bilateral position/proportion consistency between the two profile-derived estimates.
- **Confidence handling:** Confidence should default to Low/Medium unless hair occlusion is confidently ruled out for both profile images; this feature should be expected to have among the lowest baseline confidence of the eleven until validated.
- **Research/validation required:** Hair-occlusion detection reliability; whether meaningful ear measurement is achievable at all from ordinary 2D profile photos. **Report Feature vs. Numerically Scorable Feature:** Ears is flagged as a candidate for the numeric-score-unavailable state (§12 intro, §16) — it remains a mandatory report section with qualitative analysis regardless of whether a validated numeric score is ultimately supportable; no placeholder numeric score is generated if validation does not support one.

---

## 13. Overall Score Aggregation

**Overall score derivation principle:** The confirmed overall score represents facial harmony, symmetry, proportions, and feature balance (§4). It must **not** be assumed that every one of the eleven report feature areas contributes directly, equally, or at all to the overall score. The overall score should be derived only from validated scoring dimensions and/or feature-level evidence that is genuinely relevant to harmony, symmetry, proportions, and feature balance, and that meets the numeric-scoring bar defined in §12/§16 — i.e., only from features that are numerically scorable, not merely from the fact that a feature exists as a report section (§12 intro). For example, it must not be assumed automatically that Hair, Skin, Neck, or Ears contribute to the overall score merely because they exist as report sections; whether each feature contributes, and how strongly, is 🔴 TBD — REQUIRES RESEARCH / CALIBRATION, to be resolved per-feature as the validation work in §26 determines which features support a responsible, reproducible numeric score.

🔵 **Proposed conceptual strategy for combining whichever features are validated** (no formula fixed):

- **Not necessarily equal-weighted, and not necessarily all features.** Whether every numerically scorable feature contributes equally to the overall score, or whether some contribute more than others (e.g., features with more robust multi-pose geometric evidence, like Jaw or Nose, versus lower-confidence appearance-based features, like Skin, if and once Skin is validated as numerically scorable at all), is 🔴 TBD — REQUIRES CALIBRATION. No default weighting scheme should be assumed to be equal-weighted, and no default assumption should be made that all eleven features participate, just because those would be the simplest options.
- **Reliability-aware contribution.** A feature with low confidence (per §15) should not contribute to the overall score with the same strength as a feature with high confidence. The exact mechanism (down-weighting vs. exclusion vs. a hybrid) is 🔵 proposed as a design direction, not a fixed formula.
- **Minimum evidence requirement.** 🔵 Proposed: if a feature's confidence falls below a defined floor (exact floor 🔴 TBD), it should be excluded from the overall-score aggregation rather than dragging the overall score down (or up) on unreliable evidence, and this exclusion should be visible in the score's explainability data (§19), not silently applied.
- **Avoiding single-feature distortion.** 🔵 Proposed: the aggregation method should be resistant to one unusually unreliable or extreme feature signal dominating the overall score — e.g., by using an aggregation approach that is not purely a simple linear sum of raw (non-bounded) values. The specific mathematical technique (e.g., bounded weighted average vs. another approach) is 🔴 TBD — REQUIRES CALIBRATION.

**No overall-score formula or weight set is defined or implied by this document.** All weighting decisions are explicitly deferred to §26 (Research/Validation Register) and §27/§28 (Open Decisions) pending empirical calibration, consistent with the anti-hallucination rule in §5.

---

## 14. Score Range and Presentation

`PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, and `PHASE2_PRD.md` confirm that numeric scoring exists and confirm its meaning and payment visibility, but none of them specify a numeric range, scale, or presentation format (e.g., 0–100, 0–10, or a qualitative band).

🔵 **RECOMMENDED / REQUIRES PRODUCT CONFIRMATION:** A 0–100 integer scale is proposed as a familiar, easily understood presentation format for both the overall score and feature-level scores, consistent with the general style implied by the confirmed radar/harmony visualization concept. This is a **recommendation only** — it is not confirmed by any upstream document and must be explicitly confirmed with the client/product owner before implementation.

No other range or presentation format is assumed as a fallback; if 0–100 is not confirmed, this section's proposal should be revisited rather than silently defaulted to.

---

## 15. Confidence Model

Confidence is a **separate concept from the score itself** and must never be conflated with or folded silently into the numeric score value.

**Example conceptual presentation (illustrative only, not a UI specification):**

```
Feature: Jaw
Score: 82
Confidence: High
```

**Confidence should conceptually depend on:**
- Image quality of the relevant pose(s) for that feature (per the confirmed image-quality validation categories in `PHASE2_REQUIREMENTS_ANALYSIS.md` §7)
- Pose quality / pose-angle accuracy for the relevant pose(s)
- Landmark-detection confidence for the relevant landmarks
- Number of relevant, usable views actually available for that feature (per §12's per-feature pose lists)
- Cross-view agreement, where multiple views inform the same feature
- Measurement stability considerations noted per-feature in §12

🔵 **Proposed conceptual confidence levels:** High / Medium / Low, used only as illustrative categories. No numeric thresholds (e.g., "Medium = confidence score between X and Y") are defined here — those require empirical calibration and are 🔴 TBD — REQUIRES RESEARCH/VALIDATION.

**Score vs. Confidence — the essential distinction:** The **score** answers "what did the evidence show?" The **confidence** answers "how much should this score be trusted?" A feature can have a moderate score with high confidence (strong, consistent evidence pointing to a moderate result) or a moderate score with low confidence (weak or conflicting evidence that happens to average to a moderate value) — these are materially different situations and must be presented as such, not collapsed into a single number.

---

## 16. Missing / Unreliable Evidence

The system must degrade gracefully rather than fabricate measurements. Two distinct causes of a missing numeric feature score must be kept separate, consistent with the Report Feature vs. Numerically Scorable Feature distinction in §12:

- **Structural non-scorability** — the feature has no validated, approved scoring methodology at all (independent of any particular analysis's evidence quality). This is a methodology-level state, decided once per feature via the validation work in §26, not re-decided per analysis.
- **Per-instance insufficient evidence** — the feature does have a validated methodology, but *this particular* analysis's evidence (image quality, occlusion, disagreement across poses, etc.) is not sufficient to responsibly compute a score for it this time.

Both cases result in "no numeric score for this feature," but for different reasons, and both must be represented as such rather than silently omitted or fabricated. Conceptual behavior per situation:

| Situation | Conceptual behavior |
|---|---|
| A landmark cannot be detected reliably | The measurement(s) depending on that landmark are marked unavailable for that pose; do not substitute an estimated/guessed landmark position. |
| A measurement conflicts across poses (e.g., Left Profile vs. Right Profile disagree materially) | Confidence for the affected feature is reduced; the disagreement itself should be recorded as an explainability input (§19), not silently resolved by averaging without flagging it. |
| A feature has no validated scoring methodology at all (structural non-scorability) | The feature is not treated as numerically scorable by design; its report section still presents qualitative analysis; it is excluded from overall-score aggregation (§13) and from the radar/harmony chart's numeric data (§20) as a matter of methodology, not as a per-analysis judgment call. |
| A feature has a validated methodology but cannot be confidently evaluated for this analysis (per-instance insufficient evidence) | 🔴 TBD — REQUIRES PRODUCT CONFIRMATION: whether the feature score is (a) presented with a clearly labelled "insufficient evidence" state, or (b) omitted with a visible explanation, or (c) something else. This document does not decide this — it flags that a decision is needed, since `PHASE2_PRD.md` §21 already notes "Report must not silently omit scoring without explanation, nor fabricate a placeholder score" as an open item. |
| Image quality technically passed validation but measurement confidence remains weak | The score may still be computed, but confidence must reflect the weakness; passing image-quality validation is a necessary, not sufficient, condition for high measurement confidence. |
| One relevant pose contributes poor evidence for a feature that has other relevant poses | That pose's contribution to the feature's signal is down-weighted or excluded per its individual reliability (§10), rather than excluding the whole feature if other relevant poses remain usable. |

**Hard rule:** the system must never generate a fabricated measurement or placeholder numeric score to "complete" a score set — neither to cover a structurally non-scorable feature nor to cover per-instance insufficient evidence. A feature without a numeric score, for either reason, must be represented as such (per the product decision above for the per-instance case; by design for the structural case), not silently filled in.

---

## 17. Questionnaire Integration

Per `PHASE2_REQUIREMENTS_ANALYSIS.md` §4 (P2-09) and the task instructions, the 23-question questionnaire is unchanged and continues to inform personalization — but not measurement.

**Questionnaire answers MAY influence:**
- Narrative explanation of a score or measurement (e.g., framing language)
- Recommendation relevance and prioritization
- Personalization of report content
- Which observations are emphasized in the LLM-generated narrative

**Questionnaire answers MUST NOT:**
- Alter any geometric or image-derived measurement value
- Alter a computed feature score or overall score
- Be used as a substitute for missing visual evidence

**Legitimate interpretation-only cases** (documented per §12 where applicable): none of the eleven features in §12 currently identify a case where questionnaire information should affect the *measurement* itself — every feature's questionnaire note in §12 is explicitly narrative/personalization-only. If a future need arises to let questionnaire context affect *interpretation* of an already-computed score (e.g., contextualizing a measurement given a stated concern area), that must be documented explicitly as an interpretation-layer rule, clearly separated from the measurement layer, and is not currently defined by this specification.

---

## 18. LLM Responsibility

Consistent with the existing Phase 1 architectural separation between the deterministic CV layer and the generative LLM layer (`ARCHITECTURE.md` §3, §6), and with the task's explicit requirement that the LLM not be the sole authority for numeric scores:

**LLM MAY:**
- Explain measurements in plain, non-clinical language
- Explain scores and what contributed to them (using the explainability inputs defined in §19)
- Generate personalized narrative using questionnaire context
- Contextualize findings for the user
- Generate general/cosmetic recommendations, within the confirmed non-clinical boundary

**LLM SHOULD NOT:**
- Invent landmarks or measurements
- Fabricate missing data to complete a report
- Arbitrarily assign or adjust numeric scores
- Override deterministic scoring output without an explicit, documented rule for doing so
- Convert a subjective preference (the user's or its own) into an objective measurement
- Independently decide confidence levels that were not derived from the deterministic confidence model (§15)

This boundary directly implements the task's core design requirement: the scoring system must be resistant to arbitrary LLM-generated scores, with the LLM positioned as an explanatory layer, not a scoring authority.

---

## 19. Score Explainability

For the report to explain *why* a score exists, the scoring pipeline must produce, alongside each feature score, a structured record of its contributing observations — not just the final number.

**Illustrative conceptual structure (example only, not a user-facing content specification):**

```
Jaw Score: [value]
Contributing observations (example categories):
- Bilateral profile-angle consistency
- Jawline contour definition
- Proportional width balance
```

This is an example of the *category* of explainability data needed, not an approved user-facing claim or wording — actual report copy is a `REPORT_TEMPLATE.md`/`REPORT_DATA_MAPPING.md`-level concern, out of scope here.

**Data requirements for explainability (conceptual, to inform future data-contract work):**
- Which signals (per §12) were actually used for a given feature score
- Which poses contributed to those signals
- The confidence level and its main contributing factor(s) (e.g., "reduced due to profile disagreement")
- Whether any relevant signal was unavailable or excluded, and why

---

## 20. Radar / Harmony Visualization Data

The radar/harmony-style chart is confirmed as in-scope (`PHASE2_REQUIREMENTS_ANALYSIS.md` §11); this document defines only the conceptual data it consumes, not its visual design (out of scope, per the task instructions and §3 above).

**Conceptual data needed:**
- One normalized feature-level score per **numerically scorable** feature area, per the Report Feature vs. Numerically Scorable Feature distinction in §12/§16 — not automatically all eleven report areas. A feature that is structurally non-scorable, or that lacks sufficient per-instance evidence (§16), contributes no numeric value to the chart; its axis is either omitted or shown in a clearly non-numeric "unavailable" state, never a fabricated value.
- The corresponding confidence level per numerically scorable feature, so the chart's underlying data (even if not visually encoding confidence) is traceable back to reliability information
- The scoring version (§24) that produced the displayed values

Whether the chart's final visual design uses a fixed set of eleven axes (with some shown as unavailable) or dynamically renders only the currently-applicable/validated axes is a later product/design decision, not settled here — either way, only validated numerically scorable dimensions may supply actual numeric chart data, and no missing value may be fabricated to fill an axis.

**Payment-visibility rule (carried forward, not redefined here):**
- **Pre-payment:** the chart may appear only in a locked/blurred/obscured form; the overall score may be shown separately as already confirmed, but the chart's underlying feature-level data must not be exposed pre-payment, consistent with `PHASE2_REQUIREMENTS_ANALYSIS.md` §11 and `PHASE2_PRD.md` §21.17.
- **Post-payment:** the complete chart, backed by full feature-level score data, may be displayed, consistent with `PHASE2_PRD.md` §21.18.

This section defines *what data* the chart conceptually needs; it does not define chart styling, library, or layout.

---

## 21. Before/After Separation

Per `PHASE2_REQUIREMENTS_ANALYSIS.md` §12 and the task's explicit instruction, scoring and AI Before/After generation are independent concerns:

- The scoring system must not depend on whether an AI-generated "After" image looks more favorable than the original.
- Generated "After" images must never feed back into scoring of the user's original face — scores are computed only from the original seven validated pose images.
- This independence must hold even though both features may be computed within the same analysis/report generation flow — they are conceptually and (at implementation time) architecturally separate pipelines that happen to share the same input evidence set for their respective starting points (scoring starts from the seven originals; Before/After starts from the seven originals plus a recommendation, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §12).

No scoring computation described in this document reads from or depends on any Before/After-generated asset.

---

## 22. Fairness and Bias

This is a dedicated section, as required by the task instructions, covering considerations the scoring methodology must account for before implementation:

- **Demographic variation.** Facial proportions vary meaningfully across age, sex, and ethnicity. The scoring methodology must not treat any single morphology as a baseline "normal" against which others are measured as deviations. This is why §11 explicitly excludes population/demographic reference norms.
- **Skin tone / lighting interactions.** Image-derived appearance signals (notably Skin, §12.9) are known to be sensitive to interactions between skin tone and lighting/camera exposure; any implementation must be validated across a range of skin tones and lighting conditions before being trusted, not assumed to generalize.
- **Hair type variation.** Hair texture and style vary widely and affect measurability (e.g., contour/hairline detection, ear occlusion). Scoring reliability for Hair (§12.1) and Ears (§12.11) should be validated across a range of hair types, not just straight/uncovered hair.
- **Facial morphology variation.** Bilateral/symmetry-based measurements must not assume a single "typical" facial structure; genuine anatomical variation (not just asymmetry as a scoring deduction) exists across individuals and populations.
- **Gender/sex-related presentation differences.** Where relevant (e.g., Brows, Jaw, Lips can present differently across gender presentation), scoring dimensions should describe appearance-analysis relationships (symmetry, proportion, harmony) rather than gendered "ideal" targets.
- **Dataset bias.** If any future validation work (§26) involves calibration data, that dataset's demographic composition must be examined for representativeness; this document does not select or approve any dataset.
- **Model bias.** Any deterministic CV model (e.g., MediaPipe's underlying landmark model) may have documented or undocumented accuracy variation across demographic groups; this should be investigated as part of technical validation, not assumed to be bias-free by default.
- **Cultural beauty-standard bias.** The scoring system must not present a culturally specific attractiveness standard as objective fact. This is directly why the overall/feature score meaning is defined (§4) around harmony/symmetry/proportion/balance rather than attractiveness, and why Golden-Ratio-style targets are explicitly excluded.

**Explicitly prohibited (per task instructions, restated here for emphasis):** no demographic ranking system, no ethnicity-based ranking, no race-based scoring, no ethnicity-specific "ideal" values.

**Research/validation needed:** a dedicated fairness evaluation of the eventual implementation across demographic groups is required before production use; this is listed in the Research/Validation Register (§26) and must not be skipped.

---

## 23. Reproducibility

**Definition for this system:** Given the same validated seven-pose evidence set, the same scoring methodology version, and the same deterministic measurement pipeline, the numeric scores (overall and feature-level) should be the same or materially equivalent each time they are computed.

- **Deterministic score reproducibility.** Because measurement extraction, normalization, and score computation are designed to be deterministic (§8), re-running the scoring pipeline on the same evidence under the same scoring version should yield the same numeric result, modulo any accepted floating-point tolerance (exact tolerance 🔴 TBD at implementation time).
- **LLM narrative non-determinism is separate.** The LLM-generated explanation/narrative accompanying a score may vary in wording between generations (consistent with typical LLM behavior) without that variation implying the underlying score is non-reproducible. Reproducibility claims apply to the **score**, not to the **narrative text**.
- **Reproducibility does not claim cross-methodology stability.** If the scoring methodology version changes (§24), scores are expected to change; reproducibility is a same-version guarantee, not a promise that scores never change over time.

---

## 24. Scoring Versioning

Every generated score must be traceable to the scoring methodology version that produced it.

**Illustrative example only (not a fixed value or format decision):**

```
scoring_version: "phase2-v1"
```

This is an example string, not an approved identifier scheme.

**Why this matters:**
- If the scoring methodology (normalization, weighting, or formula) changes in the future, historical reports generated under an earlier version must remain explainable on their own terms — a user should not see their old report reinterpreted under a new methodology without visibility into which methodology actually produced their score.
- Versioning allows future recalibration (e.g., resolving the 🔴 TBD weighting/formula items in this document) without silently invalidating or misrepresenting previously delivered reports.
- Versioning supports the reproducibility guarantee in §23 — reproducibility is meaningful only relative to a stated version.

**Not decided here:** the exact versioning scheme, storage location, or format (this is a database/API-level concern, explicitly out of scope per §3).

---

## 25. Conceptual Scoring Data Contract

The following is a **conceptual** structure only — illustrating what data the scoring system needs to produce, not a database schema, SQL table, Prisma model, or API contract. No DATABASE.md, API_SPEC.md, or architecture change is implied or authorized by this section.

```
overall_score
overall_confidence
overall_score_contributing_features   (which numerically scorable features fed the overall score — see §13)
scoring_version

feature_scores:
  hair:    { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  brows:   { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  eyes:    { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  nose:    { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  cheeks:  { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  jaw:     { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  lips:    { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  chin:    { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  skin:    { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  neck:    { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
  ears:    { scoring_status, score, confidence, signals, measurements_used, poses_used, explanation_inputs }
```

Where, conceptually, per feature:
- `scoring_status` — conceptually distinguishes, per the Report Feature vs. Numerically Scorable Feature distinction (§12, §16): structurally non-scorable (no validated methodology exists for this feature at all) vs. numerically scorable with a score present vs. numerically scorable but insufficient evidence for this analysis. Exact enum values are an implementation detail, not fixed here.
- `score` — the feature's numeric score where `scoring_status` indicates one is available (range per §14, pending confirmation); absent/null otherwise — never a fabricated placeholder
- `confidence` — the feature's confidence level (§15), where applicable
- `signals` — which candidate signals (§12) were actually used
- `measurements_used` — the underlying raw/normalized measurements contributing to those signals
- `poses_used` — which of the seven poses actually contributed usable evidence
- `explanation_inputs` — the structured contributing-observations data needed for report explainability (§19)

All eleven feature keys are always present in this conceptual structure (reflecting that all eleven remain mandatory report sections), but a given feature's `score` is not guaranteed to be populated — that depends on `scoring_status`, consistent with §12/§13/§16/§20. This structure is explicitly conceptual and subject to revision when `DATABASE.md` and `API_SPEC.md` are updated for Phase 2 (not part of this document).

---

## 26. Research / Validation Register

Every item below cannot responsibly be finalized from `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, or `PHASE2_PRD.md` alone, and is not resolved by this specification.

| ID | Topic | Why Validation Is Needed | Potential Validation Method | Blocks Implementation? | Owner / Decision Type |
|---|---|---|---|---|---|
| RV-01 | Bounded normalization mapping function (§11) | No formula is specified upstream; inventing one would be an unsupported scientific claim | Empirical testing against a range of sample faces/poses; literature review on 2D facial-geometry normalization | Yes | Technical / Engineering |
| RV-02 | Angle/projection estimation precision from 2D profile & 45° images (Nose, Jaw, Chin, Cheeks, Neck) | 2D-derived angle/projection estimates are inherently approximate; achievable precision is unknown | Controlled testing against known ground-truth angles; comparison across repeated captures of the same subject | Yes | Technical / Engineering |
| RV-03 | Multi-view / cross-pose measurement fusion approach | Explicitly flagged as undecided in `PHASE2_REQUIREMENTS_ANALYSIS.md` §19 | Prototype and evaluate candidate fusion strategies (e.g., weighted average by confidence vs. more advanced fusion) | Yes | Technical / Engineering |
| RV-04 | Pose-angle tolerance thresholds | Explicitly flagged as undecided in `PHASE2_REQUIREMENTS_ANALYSIS.md` §19; affects measurement reliability (§10) | Empirical testing of pose-classification/validation model against a labeled sample set | Yes | Technical / Engineering |
| RV-05 | Skin appearance-signal reliability and normalization (§12.9) | Highly sensitive to lighting/camera variation; unclear whether reliable enough to score at all | Controlled multi-lighting-condition testing; possibly conclude some signals should be narrative-only, not scored | Yes | Technical / Engineering |
| RV-06 | Hair contour/coverage-signal reliability and normalization (§12.1) | Sensitive to hairstyle, hair color/texture, occlusion | Testing across a range of hairstyles/textures | Yes | Technical / Engineering |
| RV-07 | Ear measurement feasibility and occlusion detection (§12.11) | Net-new measurement category with no Phase 1 precedent | Testing against profile images with varying hair coverage | Yes | Technical / Engineering |
| RV-08 | Feature weighting for overall-score aggregation (§13) | No weighting scheme is defined or implied upstream | Calibration exercise once feature-score computation exists; possibly stakeholder input on relative emphasis | Yes | Product + Technical (joint) |
| RV-09 | Confidence-level numeric thresholds (§15) | Only qualitative High/Medium/Low levels are proposed; no thresholds defined | Empirical calibration against real measurement-quality distributions | Yes | Technical / Engineering |
| RV-10 | Minimum evidence floor for feature inclusion in overall score (§13) | No floor is defined upstream | Calibration exercise combined with RV-09 | Yes | Technical / Engineering |
| RV-11 | Insufficient-evidence feature-score presentation behavior (§16) | Explicitly flagged as open in `PHASE2_PRD.md` §21 (no silent omission, no fabricated placeholder) | Product decision informed by technical constraints once RV-09/RV-10 are resolved | Yes | Product decision |
| RV-12 | Fairness/bias evaluation of the eventual implementation (§22) | Required before responsible production use; not yet performed | Structured evaluation across demographic groups, skin tones, hair types once an implementation exists to test | Yes | Technical + Product (joint) |
| RV-13 | Cross-view agreement disagreement-range thresholds (e.g., Eyes/Lips Smile-vs-Front comparison, §12.3/§12.7) | No numeric range defined; natural expression variability is unquantified | Empirical testing across repeated captures | Yes | Technical / Engineering |
| RV-14 | Reproducibility floating-point tolerance (§23) | Not defined; depends on final implementation technology | Defined at implementation time based on chosen numeric libraries | No (implementation detail) | Technical / Engineering |
| RV-15 | Per-feature numerically-scorable determination (§12 intro, §16) — which of the eleven report features have a validated, responsible, reproducible numeric scoring methodology at all | Directly gates whether a feature is structurally scorable vs. analysis-only; currently unresolved for any feature, and specifically flagged as likely for Hair, Skin, and Ears | Complete RV-05/RV-06/RV-07 (and equivalent validation for other features) and formally record a scorable/not-yet-scorable determination per feature | Yes | Technical + Product (joint) |
| RV-16 | Which validated, numerically scorable features/dimensions are relevant to overall-score aggregation (§13) | The overall score must draw only from evidence genuinely relevant to harmony/symmetry/proportions/feature balance; this must not default to "all numerically scorable features automatically qualify" without a relevance check | Stakeholder/technical review of each numerically scorable feature's relevance to the four confirmed overall-score concepts, once RV-15 determines which features are scorable at all | Yes | Product + Technical (joint) |

---

## 27. Open Product Decisions

Product-level decisions this specification identifies but does not resolve:

| # | Decision | Notes |
|---|---|---|
| 1 | Score range/scale (0–100 vs. another format) | §14 — a 0–100 scale is recommended but not confirmed |
| 2 | Insufficient-evidence feature-score presentation behavior | §16, RV-11 — labelled "insufficient evidence" state vs. omission vs. another approach |
| 3 | Confidence-level presentation to end users | §15 — whether qualitative High/Medium/Low levels (or similar) are shown to users at all, and if so, how |
| 4 | How a structurally non-scorable (analysis-only) feature is communicated to users | §12 intro, §16, §20, RV-15 — e.g., whether the report/chart explicitly labels a feature as "analysis only, no numeric score," omits a numeric indicator silently but keeps qualitative content, or another treatment; must not be a fabricated score under any option |

These are **not** reopenings of any already-✅-confirmed decision in `PHASE2_REQUIREMENTS_ANALYSIS.md`/`PHASE2_BRD.md`/`PHASE2_PRD.md` (score meaning, payment visibility, feature-appropriateness, and the eleven feature areas remain fixed per §4). They are genuinely new, narrower product questions that only became visible once scoring methodology was analyzed in this level of detail.

---

## 28. Technical Decisions Deferred

Technical/research decisions this specification identifies but does not resolve (superset drawn from §26, restated at the decision level rather than the research-task level):

- Final per-feature scoring formulas
- Final normalization functions
- Final overall-score aggregation weights
- Calibration datasets/approach (with explicit fairness evaluation)
- Measurement reliability/confidence numeric thresholds
- Confidence-level numeric thresholds
- Cross-view/multi-pose fusion algorithm
- Implementation technology for measurement extraction (already partially addressed by the existing Phase 1 MediaPipe/OpenCV choice, but Phase-2-specific extensions such as profile-angle and contour-projection estimation are not yet validated against this stack)

None of these are resolved by this document, consistent with the anti-hallucination rule (§5) and the task's explicit prohibition on inventing formulas or weights.

---

## 29. Risks

- **Premature formalization risk.** If implementation begins before the Research/Validation Register (§26) items are addressed, the platform risks shipping an arbitrary or misleading scoring methodology — the exact risk this specification and the upstream PRD (§610–616 area) were designed to prevent.
- **Fairness risk.** Facial scoring is inherently sensitive to demographic variation; without the fairness evaluation in RV-12, the system risks systematically under- or over-scoring certain groups.
- **Reliability-masking risk.** If confidence handling (§15) is not implemented carefully, low-reliability scores could be presented with unwarranted apparent precision, undermining user trust once discovered.
- **Non-clinical boundary risk.** Scoring language (e.g., for Skin) is a plausible place for clinical-sounding framing to creep in; this is already flagged upstream (`PHASE2_BRD.md` §14) and applies directly to this specification's Skin section (§12.9).
- **Scope-creep risk.** Because scoring touches every feature area, there is a risk of implicitly inventing measurement approaches feature-by-feature without validation; the per-feature "research/validation required" notes in §12 are intended to guard against this.

---

## 30. Acceptance / Readiness Criteria

**Architecture readiness principle:** Phase 2 Architecture, Database, and API design **may proceed now**, using the conceptual scoring pipeline (§8) and conceptual data contract (§25) already defined in this specification. This specification does not need to be fully resolved before that design work begins — only before the unresolved formulas, thresholds, and weights themselves are hard-coded or treated as final. Downstream design must preserve configurable/TBD boundaries for unresolved scoring formulas, numeric thresholds, normalization functions, feature and overall-score weights, calibration datasets, confidence rules, and per-feature numerically-scorable determinations (§12, §16, RV-15/RV-16), rather than assuming any of them as finalized. Concretely, this means downstream architecture should model scoring as a pluggable/versioned component (consistent with §24 scoring versioning) whose internal formulas can be supplied or revised once the Research/Validation Register (§26) items are resolved, rather than a fixed implementation baked into the initial design.

Readiness criteria, split accordingly:

**Sufficient to begin Phase 2 architecture/database/API design:**
- [x] The conceptual scoring pipeline (§8) and its deterministic/AI stage boundaries are defined
- [x] The conceptual scoring data contract (§25), including the `scoring_status` concept for non-guaranteed feature scores, is defined
- [x] The Report Feature vs. Numerically Scorable Feature distinction (§12, §16, §20) is defined, so schemas/APIs can be designed to support an absent/unavailable feature score rather than assuming all eleven are always populated
- [x] The payment-visibility boundary for scores and the radar/harmony chart (§20) is defined

**Must remain open/configurable in that downstream design, not finalized:**
- [ ] Final per-feature and overall-score formulas, thresholds, and weights (§26, §28)
- [ ] The score range/scale confirmation (§14)
- [ ] The insufficient-evidence presentation behavior (§16, RV-11)
- [ ] Confidence-level numeric thresholds (§15, RV-09)
- [ ] The per-feature numerically-scorable determinations (§26 RV-15) and overall-score relevance determinations (§26 RV-16)

**Still required before any of the above TBD items are hard-coded as final:**
- [ ] The Research/Validation Register (§26) has assigned owners and a plan for each blocking item
- [ ] The Open Product Decisions (§27) have been routed to the appropriate decision-makers
- [ ] No formula, weight, or reference range in this document has been mistaken for an approved value during downstream design work (i.e., downstream teams have read and understood the 🔴 TBD markers as blocking for finalization, not blocking for starting design)

This specification is **not** itself an implementation readiness gate for coding the scoring engine's internals — it is a sufficient prerequisite input to *begin* architecture/database/API design work, provided that work preserves the configurable/TBD boundaries above and still addresses the deferred technical decisions in §28 before finalizing them.

---

## 31. Impact on Future Phase 2 Documents

This specification does not modify any of the following documents, but is expected to inform them once produced/updated. Per the architecture readiness principle in §30, this document is not created here, but architecture design work **may begin now** against the following architecture-level conceptual view (a restatement of §8's pipeline at the level architecture design needs, without requiring the Scoring Engine's internal formulas to be finalized first):

```
Seven Validated Images
        ↓
Pose-Specific Measurement Extraction
        ↓
Measurement Reliability
        ↓
Multi-View Evidence Processing
        ↓
Scoring Engine   [internals — formulas/weights/thresholds — remain configurable/TBD per §26/§28]
        ↓
Feature Scores / Applicable Feature Scores   [not all eleven are guaranteed — see §12, §16, §25 `scoring_status`]
        ↓
Confidence
        ↓
Overall Score   [drawn only from validated, relevant feature-level evidence — see §13]
        ↓
Report Explanation
```

| Document | Expected impact |
|---|---|
| `PHASE2_ARCHITECTURE.md` (future) | May begin design now (§30) against the architecture-level conceptual view above and §8's deterministic/AI stage boundaries. Needs a scoring-pipeline component that treats the Scoring Engine's internal formulas, thresholds, and weights as configurable/versioned (§24) rather than fixed, and that supports a feature producing no numeric score (§12, §16, §25). Needs to account for the measurement-extraction extensions implied by §9/§12 (profile-angle estimation, contour/projection estimation, appearance-based signal processing) beyond Phase 1's existing MediaPipe/OpenCV frontal-photo scope. |
| `DATABASE.md` (Phase 2 update) | May begin design now (§30) against the conceptual data contract in §25 (scores, confidence, `scoring_status`, scoring version, per-feature signal/measurement/pose traceability); schema must allow a feature's score field to be null/absent rather than requiring a value for all eleven — exact schema not defined here |
| `API_SPEC.md` (Phase 2 update) | May begin design now (§30) against the conceptual contract in §25; needs endpoints/response shapes to expose overall/feature scores, confidence, `scoring_status`, and payment-gated visibility (§20) consistent with the existing analysis/report pre/post-payment boundary pattern, and must represent an unavailable feature score explicitly rather than defaulting or omitting silently |
| `REPORT_DESIGN_SPEC.md` | Needs visual treatment for the radar/harmony chart (data needs defined in §20; visual design not defined here) and for confidence presentation (§15), if confidence is shown to users (§27) |
| `REPORT_TEMPLATE.md` | Needs content-logic support for score explainability (§19) per feature section |
| `REPORT_DATA_MAPPING.md` | Needs field-path definitions mapping the conceptual data contract (§25) into actual report content fields |
| `TASKS.md` | Needs task breakdown for measurement-extraction extensions, normalization implementation, confidence computation, and the validation work in §26 — sequenced after the Research/Validation Register items with product/technical ownership, not before |
| `TESTING_PLAN.md` | Needs coverage for scoring reproducibility (§23), confidence-model correctness (§15), missing-evidence degradation behavior (§16), and fairness/bias testing (§22) |

No changes to these documents are made or authorized by this specification.

---

## 32. Next Steps

1. Route the Research/Validation Register (§26) to technical ownership for planning and sequencing.
2. Route the Open Product Decisions (§27) to product ownership (client/product owner) for confirmation, particularly the score range (§14) and insufficient-evidence presentation behavior (§16).
3. `PHASE2_ARCHITECTURE.md`, Phase 2 `DATABASE.md`, and Phase 2 `API_SPEC.md` design work may begin now against the conceptual pipeline (§8, §31) and conceptual data contract (§25) — but that work must preserve configurable/TBD boundaries (§30) for scoring formulas, numeric thresholds, normalization functions, weights, calibration datasets, and per-feature numerically-scorable determinations, and must not hard-code any of them as final until the corresponding Research/Validation Register (§26) items are addressed.
4. Revisit this specification once empirical validation work produces enough evidence to replace any 🔴 TBD marker with an approved value — at that point, this document should be updated (not silently superseded) and its scoring version implications (§24) considered.

*This document is a design/specification artifact only. It does not implement scoring, and does not modify application code, database schemas, APIs, architecture, or any existing Phase 1 or Phase 2 documentation. It is subordinate in authority to `PHASE2_REQUIREMENTS_ANALYSIS.md`, `PHASE2_BRD.md`, and `PHASE2_PRD.md`.*
