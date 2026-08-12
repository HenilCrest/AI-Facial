# Product Requirements Document (PRD)
## AI-Powered Facial Analysis Platform — Phase 2

---

## 1. Document Information

| Field | Detail |
|---|---|
| **Document Name** | PHASE2_PRD.md — Product Requirements Document, Phase 2 |
| **Version** | 1.0 |
| **Status** | Draft — Ready for Stakeholder Review (pending resolution of Open Product Decisions, §28) |
| **Date** | August 4, 2026 |
| **Intended Audience** | Client / Business Owner (Jay Michaels), Product Owner, Development Team, QA Team, Team Lead (Tejash Patel), Future Operations Team |
| **Source Documents** | `PHASE2_REQUIREMENTS_ANALYSIS.md` (primary authority — finalized requirements baseline), `PHASE2_BRD.md` (business objectives, scope, BR2-001–BR2-014). Consulted only for Phase 1 baseline context: `PROJECT_OVERVIEW.md`, `ONBOARDING_QUESTIONNAIRE_SPEC.md`, `REPORT_DESIGN_SPEC.md`, `REPORT_TEMPLATE.md`, `REPORT_DATA_MAPPING.md`. |
| **Relationship to Phase 1** | This PRD defines an **extension** of the existing Phase 1 product. Phase 1's PRD/BRD, architecture, database, API, and report specifications remain the current baseline and are not modified by this document. |
| **Legend** | ✅ Confirmed · 🔵 Recommendation (P1, exact form not fixed) · 🔴 Open Product Decision / Technical Design Decision (explicitly unresolved) |

---

## 2. Product Summary

Phase 2 extends the existing Phase 1 AI-powered facial analysis platform from a single-photo experience into a **mandatory seven-pose guided capture experience**, and uses that richer multi-angle visual evidence to produce a **substantially enriched facial analysis report** — still organized around the same eleven confirmed feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears).

Phase 2 adds two new report capabilities on top of the enriched analysis:

- **Numeric facial-analysis scoring** — an overall score and appropriate feature-level scores, with a visual representation (a radar/harmony-style chart is in scope).
- **AI-generated Before/After visualization** — cosmetic/appearance simulations tied to report recommendations, clearly labelled as AI-generated and never presented as guaranteed outcomes.

Everything about Phase 1 that already works — authentication, the 23-question questionnaire, Stripe payment gating, the dashboard, report history, and PDF download — is **preserved and extended**, not redesigned.

Following a completed stakeholder decision round, the score meaning, Before/After scope, and pre-/post-payment visibility of new content are now **confirmed** (§15, §16, §19). Only the exact image/data retention duration and reconfirmation of the AI-service direction with the client remain genuinely open (§28).

---

## 3. Product Context / Phase 1 Baseline

The following Phase 1 capabilities exist today and form the baseline Phase 2 extends:

| Capability | Phase 1 State |
|---|---|
| Authentication | Required before questionnaire, capture, analysis, payment, or report access |
| Onboarding questionnaire | 23 questions, branching logic, personalizes the analysis |
| Photo capture | Single guided photo upload with an on-screen validation checklist |
| Facial analysis | AI-generated, personalized using questionnaire answers |
| Report structure | 11 fixed feature areas, always present |
| Payment | Stripe only, one-time payment, gates full report access |
| Dashboard | Basic, shows only the authenticated user's own reports, with "Start New Analysis" |
| Output | Branded, downloadable PDF |

**What Phase 2 changes:**
- The single guided photo upload becomes a **mandatory seven-pose guided capture** (Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head).
- The facial analysis becomes **multi-pose evidence-based** rather than single-image-based.
- The report gains **numeric scoring** and **AI-generated Before/After visualization** as new content types.

**What Phase 2 does not change:** the questionnaire itself, authentication, Stripe payment gating, the dashboard concept, or the branded PDF output mechanism. These are extended to accommodate new content, not rebuilt.

---

## 4. Product Goals

Translated from `PHASE2_BRD.md` §5 (OBJ2-01 through OBJ2-06):

- **G1 — Multi-pose capture.** Replace the single-photo upload with a mandatory, guided seven-pose capture workflow supporting both camera capture and file upload.
- **G2 — Enriched report.** Use multi-pose evidence to produce a substantially richer, more detailed, more visual report while continuing to cover the same eleven feature areas.
- **G3 — Scoring.** Give users a simple, comparable way to understand their results via an overall score, feature-level scores, and a visual representation.
- **G4 — Before/After visualization.** Give users a cosmetic, appearance-oriented visualization of recommendations, bounded by strict non-clinical and labelling constraints.
- **G5 — Preserve Phase 1 investment.** Extend, never redesign, authentication, the questionnaire, Stripe gating, the dashboard, and report delivery.
- **G6 — Stay non-clinical.** Keep every new surface (report narrative, scoring, Before/After) strictly general/cosmetic — never medical, diagnostic, or outcome-guaranteeing.

---

## 5. Non-Goals

Phase 2 explicitly does **not** attempt to solve or include:

- Medical diagnosis, clinical assessment, surgical planning, or disease detection, on any surface.
- Guaranteed treatment-outcome prediction.
- Phased/staged "treatment protocol" report structures.
- Facial-age estimation.
- Normative/population-comparison reference measurements.
- Any redesign or expansion of the 23-question questionnaire.
- Any redesign of authentication or the Stripe payment system.
- Any redesign of the admin/internal platform (unless independently required by a future decision).
- A second payment method, automated email, or marketing/conversion-tracking capabilities.
- A conversational AI assistant, an internal report-review/admin capability, or subscription/recurring billing — all remain future-phase candidates per `PHASE2_BRD.md` §16.

Defining a scoring formula, an image-generation model/provider, or any database/API/architecture design is also explicitly out of scope for this PRD — see §29.

---

## 6. Target Users

- **Primary users:** Authenticated end users completing a facial analysis — the same user population as Phase 1. No new user role is introduced by Phase 2.
- **Secondary users:** The client's internal team (dashboard/report consumers), consistent with Phase 1's `PROJECT_OVERVIEW.md` §4.

No additional personas (clinicians, partner businesses, admins with report-editing rights) are confirmed in any source document and none are introduced here.

---

## 7. Phase 2 User Journey

```mermaid
flowchart TD
    A[Authenticated User] --> B[Start New Analysis]
    B --> C[Existing 23-Question Questionnaire]
    C --> D[Seven-Pose Capture]
    D --> E[Per-Pose Validation]
    E -->|All 7 Valid| F[Multi-Pose Facial Analysis]
    F --> G[Generate Phase 2 Analysis Results]
    G --> H[Existing Payment / Unlock Boundary]
    H --> I[Full Enriched Report]
    I --> J[Branded PDF Download]
    J --> K[Dashboard / Report History]
```

**Note:** Scoring (§15) and AI Before/After visualization (§16) are both confirmed Phase 2 capabilities and are included within "Generate Phase 2 Analysis Results" / "Full Enriched Report" above. ✅ **Confirmed payment-visibility boundary:** The overall score may be shown as part of a pre-payment preview, ahead of the Payment/Unlock Boundary shown above. Feature-level scores, the full radar/harmony chart, and the full Before/After visualization are available only after the Payment/Unlock Boundary; before it, the radar/harmony chart and Before/After visualization may be shown only as a locked/blurred preview. See §15, §16, and §19 for detail.

Supporting journeys (resume, invalid pose, poor quality image, replace, remove, dashboard, and failure handling) are detailed as acceptance criteria in §21 and referenced throughout §9–§16.

---

## 8. Functional Requirements

Each requirement traces to a BR2 business requirement and/or a PHASE2_REQUIREMENTS_ANALYSIS (P2-xx) source item. Detailed acceptance criteria for the highest-risk requirements appear in §21; where not repeated there, acceptance criteria are given inline.

| ID | Requirement | Behavior | Priority | Source |
|---|---|---|---|---|
| P2-FR-001 | Seven mandatory poses | User must successfully complete and validate all seven poses (Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head) before full facial analysis can begin. | P0 | BR2-001, P2-01 |
| P2-FR-002 | Dual capture method | Every pose slot must accept either direct camera capture or file/image upload, at the user's choice. | P0 | BR2-002, P2-02 |
| P2-FR-003 | Any-order completion | ~~Users may complete the seven poses in any sequence; no pose is a prerequisite for starting another.~~ **Superseded 2026-08-11** — poses must be captured in the fixed order (Front Face first); see §21.2. | P0 | BR2-003, P2-03 |
| P2-FR-004 | Progress visibility | The product must display overall completion progress (e.g., "3/7 poses completed") at all times during capture. | P0 | BR2-004, P2-04 |
| P2-FR-005 | Per-pose state visibility | Each pose slot must show an understandable state: Pending, Uploaded/Captured, Validating, Valid, or Rejected. | P0 | BR2-004, P2-04 |
| P2-FR-006 | Automatic pose validation | Every submitted image must be automatically checked against the pose slot it was submitted for, and rejected with guidance if it does not match (e.g., a frontal image submitted as "Left Profile"). | P0 | BR2-005, P2-05 |
| P2-FR-007 | Automatic image-quality validation | Every submitted image must be automatically checked for face detection, exactly one usable face, sufficient sharpness, adequate lighting, no material obstruction, appropriate framing, required facial/head regions visible, and overall usability, before being marked complete. | P0 | BR2-006, P2-06 |
| P2-FR-008 | Replace pose image | A user may replace an already-provided pose image (valid or rejected) with a new one before analysis begins. | P0 | BR2-007, P2-07 |
| P2-FR-009 | Remove pose image | A user may remove a previously provided pose image before analysis begins; the pose returns to an incomplete state and overall progress decreases accordingly. | P0 | BR2-007, P2-07 |
| P2-FR-010 | Recapture/re-upload pose image | A user may recapture (camera) or re-upload (file) a pose image in place of a rejected or previously accepted one. | P0 | BR2-007, P2-07 |
| P2-FR-011 | Resumable capture | Incomplete capture progress must persist for the authenticated user across sessions (e.g., they can leave after 4/7 and resume from 4/7 later). | P0 | BR2-008, P2-08 |
| P2-FR-012 | Unchanged questionnaire | The existing 23-question questionnaire must be used without modification and must continue to inform report personalization. | P0 | BR2-009, P2-09 |
| P2-FR-013 | Multi-pose combined evidence | The analysis must treat the seven validated poses as a combined evidence set per feature area rather than analyzing each image in isolation. | P0 | P2-09 (§9 of requirements analysis) |
| P2-FR-014 | Enriched 11-feature report | The report must continue to cover exactly the eleven existing feature areas (no addition or removal), enriched with multi-pose evidence, multi-angle observations, clearer explanations, relevant user imagery per section, structured findings, and continued questionnaire personalization. | P0 | BR2-010, P2-10 |
| P2-FR-015 | Overall numeric score | The report must present a single overall facial-analysis score representing facial harmony, symmetry, proportions, and feature balance, in neutral non-clinical framing; this score may be shown before payment. | P0 | BR2-011, P2-11 |
| P2-FR-016 | Feature-level scores | The report must present appropriate, feature-appropriate scores aligned to the eleven feature areas, to the extent feature-level scoring makes sense per feature; these remain locked until payment/unlock. | P0 | BR2-011, P2-11 |
| P2-FR-017 | Visual score representation | Scoring must include a visual representation (a radar/harmony-style chart is in scope; exact design not fixed here); shown only as a locked/blurred preview before payment, complete only after payment/unlock. | P1 (chart implementation) / P0 (that scoring has a visual representation, and its payment visibility) | BR2-011, P2-11 |
| P2-FR-018 | AI Before/After visualization | The report must include AI-generated Before/After visualization tied to recommendations for feature areas where a meaningful, visualizable cosmetic recommendation exists (not required for all eleven), limited to conservative cosmetic transformations, meeting the constraints in §16; shown only as a locked/blurred preview before payment, full visualization only after payment/unlock. | P0 | BR2-012, P2-12 |
| P2-FR-024 | Post-analysis capture-set immutability | Once multi-pose analysis has begun, the seven-pose capture set is immutable for that analysis; the user must use "Start New Analysis" to submit a different set of photos. | P0 | BR2-007, §6 of requirements analysis |
| P2-FR-019 | Non-clinical boundary | All recommendations, scoring language, and Before/After framing must remain general, cosmetic, and appearance-oriented — never medical, clinical, diagnostic, or outcome-guaranteeing. | P0 | BR2-013, P2-13 |
| P2-FR-020 | Phase 1 system preservation | Authentication, user ownership, questionnaire, Stripe payment gating, dashboard, report history, report viewing, and PDF download must continue to function, extended rather than redesigned. | P0 | BR2-014, P2-14 |
| P2-FR-021 | Feature-specific image crops | Report sections may include feature-specific crops drawn from relevant poses. | P1 | Requirements analysis §10, §15 |
| P2-FR-022 | Geometry/annotation overlays | Report imagery may include annotated/geometry-style visual evidence where useful. | P1 | Requirements analysis §10, §15 |
| P2-FR-023 | Evidence traceability | The report must make it clear which pose(s) support which finding/section. | P0 | P2-10 |

---

## 9. Seven-Pose Capture Requirements

- **Mandatory poses (P0):** Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head. No pose may be skipped, substituted, or made optional.
- **Capture method (P0):** Both direct camera capture and file/image upload must be available for every pose slot, at the user's discretion, every time a pose is being provided or re-provided.
- **Order (P0):** No forced sequence. The user interface must allow moving freely between pose slots.
- **Progress (P0):** A persistent, understandable indicator of overall progress (e.g., "N/7 poses completed") must be visible throughout capture.
- **Per-pose state (P0):** Each slot must clearly communicate one of: Pending, Uploaded/Captured, Validating, Valid, Rejected. (The underlying state machine implementation is a technical design decision — see §29.)
- **Validation gate (P0):** Full facial analysis cannot begin until all seven poses are in the Valid state.
- **Replace / remove / recapture / re-upload (P0):** Available for any pose prior to analysis start. Removing a valid pose returns it to incomplete and reduces the progress count.
- **Resumability (P0):** Incomplete progress must be associated with the authenticated user and analysis, and must survive the user leaving and returning in a later session.
- ✅ **Confirmed — post-analysis immutability (P0):** Once multi-pose analysis has begun, the seven-pose capture set is immutable for that analysis — the user cannot replace, remove, recapture, or re-upload an individual pose image for that same analysis. A user who wants different photos must use the existing **Start New Analysis** flow to begin a new analysis/capture journey. The existing analysis/report remains historically consistent with the original seven images used to generate it. No refund/re-payment behavior beyond existing payment behavior is implied by this decision. This applies only after analysis has begun; before analysis begins, the replace/remove/recapture/re-upload behavior above remains fully available.

---

## 10. Pose Validation Requirements

- The product must automatically verify that a submitted image reasonably corresponds to the pose slot selected by the user.
- A mismatch (e.g., a frontal photo submitted under "Left Profile") must be rejected, not silently accepted, and the user must receive understandable guidance about the mismatch.
- Pose validation and image-quality validation (§11) are distinct product concerns and may be communicated to the user separately or together, provided the reason for rejection is clear.
- 🔴 **TECHNICAL DESIGN DECISION:** The algorithm, model, or classification approach used to determine pose correctness, and any angle-tolerance thresholds, are not defined here.

---

## 11. Image Quality Validation Requirements

Every submitted pose image must pass quality validation before being marked Valid. At the product level, validation categories are:

- Face detected
- Exactly one usable face present
- Correct pose (per §10)
- Sufficient sharpness (not excessively blurred)
- Adequate lighting
- No material obstruction of the face
- Appropriate framing
- Required facial/head regions visible for that specific pose
- Overall usability for downstream analysis

**User feedback:** On rejection, the user must receive a clear, actionable reason (e.g., "image too dark," "face not fully visible," "incorrect pose") sufficient to know what to fix.

**Rejection behavior:** A rejected image does not advance the pose to Valid; the pose remains incomplete and the user is guided to retry (replace, recapture, or re-upload).

**Retry behavior:** Users must be able to retry a rejected pose by replacing, recapturing, or re-uploading the image. Any technical, abuse-prevention, rate-limit, or operational retry limits are deferred to technical design (§29).

🔴 **TECHNICAL DESIGN DECISION:** What counts as "sufficient" sharpness, "adequate" lighting, or "material" obstruction in measurable/numeric terms is not defined here.

---

## 12. Multi-Pose Analysis Product Requirements

- Once all seven poses are Valid, the platform must treat them as a single **combined evidence set**, feeding the eleven feature areas per the traceability baseline in §13, rather than analyzing each pose image in isolation.
- Where multiple poses provide overlapping or complementary information for a feature, the analysis should draw on all relevant available poses rather than defaulting to one "primary" image.
- There is no confirmed requirement to support partial-pose analysis — analysis begins only once all seven poses are validated, consistent with §9.
- 🔴 **TECHNICAL DESIGN DECISION:** The exact method of reconciling conflicting or redundant signals across multiple pose views ("measurement fusion") is not defined here.

---

## 13. Pose-to-Feature Traceability

This is a **product/report evidence mapping**, not a CV implementation plan. Technical design may refine exactly which poses and measurements feed each feature, provided multi-pose evidence materially improves the analysis for that feature.

| Feature | Relevant Pose(s) | Expected Phase 2 Improvement |
|---|---|---|
| Hair | Front + Top of Head | Crown/coverage visibility not available in Phase 1's front-only photo |
| Brows | Front + Left/Right 45° (where useful) | Arch depth/projection not visible head-on |
| Eyes | Front + Left/Right 45° + Smile (where useful) | Dynamic lid behavior under expression; depth cues from 45° angles |
| Nose | Front + Left Profile + Right Profile + 45° (where useful) | Nasal angle, contour, and projection — largely unmeasurable from a front-only photo |
| Cheeks | Front + Left/Right 45° | Zygomatic (cheekbone) projection and contour depth |
| Jaw | Front + Left/Right Profiles + Left/Right 45° | Jawline definition and angle — profile-dependent |
| Lips | Front + Smile + Profile (where relevant) | Dynamic lip behavior under expression; profile projection |
| Chin | Front + Left/Right Profiles | Chin projection — inherently a profile measurement |
| Skin | Multiple usable facial views | Reduces single-angle lighting/shadow bias; broader facial coverage |
| Neck | Front + Left/Right Profiles | Jaw-to-neck transition — profile-dependent |
| Ears | Left Profile + Right Profile | Net-new capability — not reliably visible in Phase 1's front-only photo |

---

## 14. Enriched Report Requirements

The report remains organized around the same eleven feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears) — no addition or removal — and becomes richer through:

**P0 (confirmed, mandatory):**
- More detailed, feature-specific analysis per section, grounded in multi-pose evidence
- Multi-angle observations surfaced where relevant to a feature
- Clearer explanation of findings than Phase 1's single-photo-derived content
- Relevant user images displayed within each feature section
- Structured findings consistent with Phase 1's existing report content model
- Continued personalization using the unchanged questionnaire
- General/cosmetic recommendations only (§16, §19 non-clinical boundary)
- Improved overall visual presentation
- Continued branded, downloadable PDF output
- Clear traceability between which pose(s)/visual evidence supports which finding

**P1 (valuable enhancement, exact form not fixed):**
- Feature-specific image crops per section
- Facial geometry/annotation overlays on report imagery
- Extended report metadata/header details (building on Phase 1's existing Report Metadata concept)

This is a content-type expansion of the existing 11-section report, not a new report concept. Exact CV algorithms, LLM prompt design, and visual/layout implementation are technical design matters (§29).

---

## 15. Scoring Product Requirements

**Confirmed capability (P0):**
- An overall facial-analysis score.
- Appropriate feature-level scores, aligned to the eleven feature areas to the extent feature-level scoring makes sense per feature.
- A visual representation of scoring (a radar/harmony-style chart is in scope; exact visual design is P1).
- User-facing explanation: the report must present the score(s) with enough context that the user understands what they're looking at (without this document defining what that context says — see below).
- Scores must be presented consistently within a given report and framed in strictly non-clinical language (§19).

✅ **Confirmed — overall score meaning (P0):** The overall score represents a combination of facial harmony, symmetry, proportions, and feature balance, expressed only in neutral, non-clinical, appearance-analysis framing. It must not be labelled or described as a Beauty Score, Attractiveness Score, Golden Ratio Score, Medical Score, or Health Score, unless separately approved in the future. This defines what the score represents, not how it is calculated.

✅ **Confirmed — feature-level score meaning (P0):** Feature-level scoring is feature-appropriate rather than identical across all eleven feature areas. A feature score represents an appropriate combination of relevant appearance-analysis factors for that feature (harmony, symmetry where applicable, proportional relationships where applicable, feature balance, presentation/appearance characteristics where appropriate). Not every feature is assumed to use identical inputs (e.g., Hair/Skin may need different signals than Nose/Jaw/Chin).

✅ **Confirmed — payment visibility (P0):** The overall score may be shown before payment as part of the pre-payment preview/teaser experience. Detailed feature-level scores remain locked until payment/unlock. Before payment, the radar/harmony-style chart may be shown only as a locked or blurred/obscured preview and must not expose complete detailed chart data; the complete visualization is available only after successful payment/unlock. This preserves, and does not redesign, the existing Stripe/webhook-exclusive unlock mechanism (§19); frontend return from Stripe alone is not sufficient proof of payment.

🔴 **TECHNICAL FOLLOW-UP:** A dedicated `PHASE2_SCORING_SPEC.md` can now be created, since the product meaning of the score is approved above, covering calculation methodology, inputs/signals, normalization, reference/baseline approach, weighting, missing-measurement handling, reproducibility, versioning, and fairness/bias treatment. It is not created by this PRD. **No formula, weighting scheme, disallowed score name (e.g., "attractiveness score," "beauty score," "golden-ratio score"), or reference baseline is assumed or implied by this PRD.**

---

## 16. AI Before/After Product Requirements

**Purpose:** Provide a visual, cosmetic/appearance simulation associated with report recommendations, to make recommendations feel more tangible.

**Confirmed constraints (P0):**
- Original user images must always remain preserved and unmodified.
- Generated images must be conceptually and, where displayed, visually distinguishable from originals — treated as a separate asset category.
- Before and After must be clearly, visibly distinguishable to the user wherever shown.
- Generated images must be labelled as **AI-generated / simulated / illustrative**.
- Generated visuals must never be presented as a guaranteed real-world outcome.
- Generated assets must remain correctly associated with the authenticated user and their specific analysis (user ownership).
- Identity should be preserved as appropriately as technically feasible.
- The visualization should avoid introducing unrelated or unrequested facial changes.
- A failed generation attempt must not corrupt the original analysis, the original images, or the rest of the report.
- The report must be able to clearly distinguish original visual evidence from generated visualization at all times.

✅ **Confirmed — selective feature coverage (P0):** Before/After visualization is not required for all eleven feature areas. It is generated only for feature areas where there is a meaningful cosmetic/appearance recommendation, the recommendation can reasonably be visualized, the generated visualization provides genuine user value, and the visualization remains within the non-clinical boundaries in §19. It is not forced for a feature simply because the feature exists in the report; the full written report still covers all eleven feature areas regardless of Before/After eligibility (§14).

✅ **Confirmed — allowed transformation types (P0):** Before/After visualizations may show conservative cosmetic and appearance-oriented changes, which may include (where appropriate): hairstyle/grooming changes, eyebrow styling, facial-hair styling, skin-presentation improvements, other conservative appearance-oriented changes, and subtle feature-level cosmetic visualization where appropriate. The system must avoid broad uncontrolled facial reshaping, unrelated facial changes, medical treatment simulation, surgical outcome simulation, guaranteed treatment-result representation, and disease/clinical correction simulation. Generated results remain AI-generated, simulated, illustrative, and non-guaranteed; identity preservation remains an important product expectation.

✅ **Confirmed — payment visibility (P0):** Before payment, AI-generated Before/After visualization may be represented only as a locked preview or a blurred/obscured preview — the actual usable/generated visualization must not be fully exposed. After successful payment/unlock, the actual Before/After visualization becomes available. Original/Before and AI-generated/Simulated-After must continue to be clearly distinguished at all times. This does not weaken, and does not redesign, the existing payment gate (§19).

🔴 **TECHNICAL DESIGN DECISION:** Image-generation model, provider, hosting approach (API vs. self-hosted), and generation pipeline design are not decided here.

---

## 17. Existing Phase 1 Compatibility

| Concept | Phase 2 Treatment |
|---|---|
| Authentication | Preserved unchanged |
| User ownership | Preserved; extended naturally to seven pose images, scores, and generated Before/After assets |
| 23-question questionnaire | Preserved unchanged; continues to personalize analysis |
| Uploaded images | Extended from one image to seven pose-tagged images per analysis |
| Analyses | Preserved concept; content enriched per §14–§16 |
| Stripe payment gating | Preserved unchanged, webhook-exclusive mechanism; gating boundary for new content confirmed — see §15, §16, §19 |
| Report unlock | Preserved unchanged mechanism |
| Dashboard | Preserved; report history should reasonably reflect enriched Phase 2 content |
| Report viewing / PDF download | Preserved and extended to render enriched content |

No Phase 1 preserved feature is redesigned by this PRD. Any apparent conflict between a Phase 2 requirement and Phase 1 behavior should be raised as an open question rather than resolved by assumption.

---

## 18. Dashboard / Report History Behavior

- The existing dashboard concept (user-owned report list, "Start New Analysis" entry point) is preserved.
- Phase 2 analyses must appear in the same report history alongside any pre-existing Phase 1 reports, unless a future decision states otherwise.
- Report list entries for Phase 2 analyses should reasonably reflect the enriched content (e.g., that scoring and/or Before/After exist for that report), without this PRD prescribing exact list-item UI.
- Existing Phase 1 report history must remain accessible; Phase 2 does not remove or migrate prior report data.

---

## 19. Payment / Unlock Product Behavior

- The existing Stripe-based, one-time-payment, webhook-exclusive unlock mechanism is preserved unchanged as the gating mechanism. Frontend return from Stripe alone is not sufficient proof of payment.
- Payment continues to gate the full report as it does in Phase 1.

✅ **Confirmed — payment visibility for new Phase 2 content types (P0):**
- The overall score may be visible before payment, as part of the pre-payment preview/teaser experience.
- Detailed feature-level scores remain locked until payment/unlock.
- The radar/harmony chart may be shown only as a locked or blurred/obscured preview before payment; the complete chart is available only after payment/unlock.
- AI-generated Before/After visualization may be shown only as a locked or blurred/obscured preview before payment; the full, usable visualization is available only after payment/unlock.

None of these affect the payment mechanism itself — only which content sits on which side of the existing gate. See §21 for the corresponding acceptance criteria.

---

## 20. Error and Recovery States

Product-level behavior only; no technical error codes are defined here.

| Situation | Required Product Behavior |
|---|---|
| Incorrect pose submitted | Reject; explain the pose mismatch; pose remains incomplete; user may retry |
| No face detected | Reject; explain that no face was detected; user may retry |
| Multiple faces detected | Reject; explain that exactly one face is required; user may retry |
| Poor lighting | Reject; explain the lighting issue; user may retry |
| Blurry image | Reject; explain the sharpness issue; user may retry |
| Obstruction (e.g., hair, glasses, hand) | Reject; explain the obstruction; user may retry |
| Framing issue (cropped/incomplete region) | Reject; explain the framing issue; user may retry |
| Upload/capture failure (technical) | Inform the user the attempt failed; do not mark the pose complete; allow retry |
| Validation failure (any category) | Pose remains incomplete; clear, specific reason shown; no silent acceptance |
| Multi-pose analysis failure | Do not corrupt the seven valid pose images; do not expose partial/incomplete results as if final; provide understandable retry/recovery guidance |
| User attempts to modify a pose after analysis has begun | Reject the modification; explain that the capture set is immutable for this analysis; direct the user to "Start New Analysis" if they want to use different photos |
| Scoring unavailable | Report must not silently omit scoring without explanation, nor fabricate a placeholder score; exact fallback behavior is 🔴 open — see §28/§29 |
| Before/After generation failure | Must not corrupt the underlying report or original analysis; report remains deliverable without the failed visualization; user receives understandable messaging |
| Report-generation failure (overall) | Do not deliver a corrupted or partial report as if complete; provide understandable retry guidance |

🔴 **TECHNICAL DESIGN DECISION:** Specific retry counts, backoff behavior, and error-code taxonomies are not defined here.

---

## 21. Functional Acceptance Criteria

### 21.1 All Seven Poses Mandatory

> Requirement: All seven poses are mandatory.
>
> **Given** an authenticated user has completed six valid poses
> **When** the seventh pose has not been successfully validated
> **Then** the product must not allow full facial analysis to begin.
>
> **Given** all seven required poses have successfully passed validation
> **When** the user proceeds
> **Then** the product may allow the analysis flow to begin.

### 21.2 Any Order

> **Given** an authenticated user is in the seven-pose capture flow
> **When** they select any incomplete pose slot, regardless of which other slots are complete
> **Then** the product must allow them to provide that pose without requiring prior slots to be completed first.

**2026-08-11 client direction — supersedes the acceptance criterion above:** poses must now be captured in the fixed `POSE_TYPES` order (Front Face → Left Profile → Right Profile → Left 45° → Right 45° → Smile → Top of Head), enforced independently by both the capture UI (`CapturePoseGrid.tsx`) and the API (`capture/service.py::submit_pose`, `409 POSE_OUT_OF_ORDER`). A user may still redo an earlier, already-`VALID` pose — doing so resets every later pose back to an incomplete state (§21.6/§21.7 below), since those poses were validated, including cross-slot face-identity matching, against a photo that no longer exists. See `docs/superpowers/specs/2026-08-11-pose-capture-order-design.md` for the full record of this decision, including why: it lets the already-existing cross-slot face-identity check (§21.4-adjacent, `pose_validation.py::face_identity_consistent`) compare every frontal-family pose against Front Face specifically, which any-order capture couldn't guarantee.

### 21.3 Progress Visibility

> **Given** a user has completed 3 of 7 poses
> **When** they view the capture screen
> **Then** the product must display "3/7 poses completed" (or equivalent) and the per-pose state for each of the seven slots.

### 21.4 Pose Validation (Mismatch)

> **Given** a user selects the "Left Profile" pose slot
> **When** they submit an image that is actually a frontal photo
> **Then** the product must reject the image, explain that the submitted image does not match the expected pose, and leave the "Left Profile" slot incomplete.

### 21.5 Image Quality Validation (Rejection)

> **Given** a user submits an image for any pose slot
> **When** the image fails one or more quality checks (blur, lighting, obstruction, framing, face count)
> **Then** the product must reject the image, present a clear and specific reason, and leave that pose slot incomplete, allowing the user to retry.

### 21.6 Replace Before Analysis

> **Given** a user has a Valid image in a given pose slot
> **When** they choose to replace it with a new image
> **Then** the new image must independently pass pose and quality validation before the slot is marked Valid again, and progress must accurately reflect the slot's state throughout.

**2026-08-11 addendum (§21.2):** if the replaced slot is *earlier* than the current next-expected pose in the fixed order, every later pose slot is also reset to an incomplete state (its row deleted, reporting `PENDING` — same as §21.7's "returns to an incomplete state") rather than kept `Valid`/`Rejected` against a photo that no longer exists.

### 21.7 Remove Before Analysis

> **Given** a user has a Valid image in a given pose slot
> **When** they remove it
> **Then** that slot returns to an incomplete state, overall progress decreases accordingly, and full facial analysis cannot begin until all seven slots are Valid again.

**2026-08-11 addendum (§21.2):** the same cascade described in §21.6 applies here too — removing an earlier pose resets every later pose slot, not just the one removed.

### 21.8 Resume Incomplete Capture

> **Given** a user has four valid poses
> **And** leaves the platform
> **When** the same authenticated user returns to the incomplete analysis
> **Then** the four valid poses must remain associated with that analysis,
> **and** the UI must show 4/7 completed,
> **and** the user must be able to continue with the remaining three poses.

### 21.9 Analysis Gating

> **Given** fewer than seven poses are Valid
> **When** the user attempts to proceed to analysis
> **Then** the product must prevent analysis from starting and indicate which poses remain incomplete.

### 21.10 Enriched Report Coverage

> **Given** a completed Phase 2 analysis
> **When** the report is generated
> **Then** the report must contain content for all eleven feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears), each making use of relevant multi-pose evidence per §13, with no feature area omitted.

### 21.11 Scoring Presence

> **Given** a completed Phase 2 report
> **When** the user views it (subject to the pre/post-payment placement resolved per §28)
> **Then** the report must present an overall score, appropriate feature-level scores, and a visual representation of scoring.

### 21.12 Before/After Labelling and Preservation

> **Given** a completed Phase 2 report includes AI-generated Before/After visualization
> **When** the user views it
> **Then** the generated image must be clearly labelled as AI-generated/simulated/illustrative, the original image must remain unmodified and available, and Before and After must be visually distinguishable from one another.

### 21.13 Before/After Generation Failure

> **Given** AI Before/After generation fails for a given analysis
> **When** the report is delivered
> **Then** the original analysis and the rest of the report must remain intact and deliverable, and the user must receive understandable messaging about the missing visualization.

### 21.14 Phase 1 Regression Compatibility

> **Given** an existing authenticated user with prior Phase 1 reports
> **When** Phase 2 is delivered
> **Then** the user's existing reports must remain visible and downloadable in the dashboard, and authentication, payment gating, and PDF download must continue to function without regression.

### 21.15 Overall Score Pre-Payment

> **Given** an analysis has successfully completed
> **And** payment has not yet been confirmed
> **When** the user reaches the pre-payment results experience
> **Then** the overall score may be displayed
> **and** detailed feature-level scores must remain locked.

### 21.16 Feature Scores Post-Payment

> **Given** payment has been successfully confirmed through the existing unlock mechanism
> **When** the user views the full report
> **Then** applicable feature-level scores must be available.

### 21.17 Radar Chart Pre-Payment

> **Given** payment has not yet been confirmed
> **When** the scoring visualization is presented
> **Then** the full radar/harmony chart data must not be exposed
> **and** only a locked or obscured preview may be shown.

### 21.18 Radar Chart Post-Payment

> **Given** payment has been successfully confirmed
> **When** the user views the full report
> **Then** the complete radar/harmony-style visualization may be displayed.

### 21.19 Before/After Pre-Payment

> **Given** AI Before/After visualization exists for the analysis
> **And** payment has not yet been confirmed
> **When** the user views the pre-payment experience
> **Then** the actual full visualization must remain locked
> **and** only an obscured/locked preview may be presented.

### 21.20 Before/After Post-Payment

> **Given** payment has been successfully confirmed
> **And** a meaningful Before/After visualization was generated
> **When** the user views the unlocked report
> **Then** the full visualization must be accessible
> **and** it must clearly identify the generated After image as AI-generated/simulated.

### 21.21 Selective Before/After

> **Given** a report contains all eleven feature areas
> **When** Before/After eligibility is determined
> **Then** a visualization must not be required merely because a feature section exists
> **and** Before/After should be limited to features where a meaningful cosmetic visualization is appropriate.

### 21.22 Immutable Capture Set

> **Given** all seven pose images were validated
> **And** multi-pose analysis has begun
> **When** the user attempts to modify one of those pose images for that analysis
> **Then** the existing capture set must not be modified.
>
> **If** the user wants to use different photos
> **Then** the user must begin a new analysis through Start New Analysis.

### 21.23 Pre-Analysis Modification

> **Given** analysis has not yet begun
> **When** the user replaces, removes, recaptures, or re-uploads a pose
> **Then** the existing pre-analysis modification behavior must remain available
> **and** progress must update correctly.

---

## 22. Prioritization

Priorities are carried forward from `PHASE2_REQUIREMENTS_ANALYSIS.md` §15 and are not altered by this PRD.

**P0 — Core Phase 2 (confirmed, must not be demoted):**
Seven mandatory poses; camera capture; file upload; any-order completion; pose progress tracking; automatic pose validation; image-quality validation; replace/re-upload/remove; resume incomplete capture; multi-pose analysis; unchanged questionnaire integration; richer analysis of all 11 features; overall numeric score; feature-level scoring; AI-generated Before/After visualization (as a capability); existing authentication/ownership compatibility; existing Stripe gating compatibility; dashboard/report compatibility; branded enriched PDF report.

**P1 — Valuable enhancement (exact form not yet fixed):**
Radar/harmony chart as the specific visual representation of scoring; feature-specific image crops per section; facial geometry/annotation overlays; extended report metadata/header details.

**P2 — Optional/future (not confirmed for Phase 2):**
Anything resembling a phased/clinical "treatment protocol" structure; normative population-comparison metrics; facial-age estimation — none of these are confirmed and all remain excluded.

**OPEN — Requires further client confirmation before finalized scoping:**
Exact image/data retention duration and deletion lifecycle; reconfirmation of the AI-service direction with the client.

No P1/P2/OPEN item has been promoted to P0 in this document.

---

## 23. UX/Product Principles

- **Clear guidance at every step** — the user should always know what pose is expected and why a submission was rejected.
- **Transparent validation** — validation outcomes (accepted/rejected) and reasons must be visible, not hidden or inferred.
- **No hidden failure** — analysis, scoring, or generation failures must be communicated to the user, never silently swallowed.
- **Progress visibility** — overall and per-pose progress must be visible throughout capture.
- **Generated imagery clearly identified** — AI-generated Before/After content must always be visually and textually distinguishable from real evidence.
- **Non-clinical language** — all copy (recommendations, scoring, Before/After) must read as general/cosmetic guidance, never medical or diagnostic.
- **Responsive, mobile-friendly capture** — the seven-pose flow (especially camera capture) must work well across device form factors, though exact responsive design is not specified here.

This PRD does not define a visual design system; see `REPORT_DESIGN_SPEC.md` for Phase 1 visual precedent that Phase 2 technical/design work should extend.

---

## 24. Privacy / User Trust Requirements

Product-level requirements only:

- Facial images (now seven per analysis, plus any generated Before/After assets) are sensitive user content and must be treated accordingly.
- Correct user ownership must be maintained across all seven pose images, scores, and generated assets — a user must only ever access their own data.
- Original images must always be preserved, unmodified, regardless of any generated derivative content.
- Generated Before/After assets must remain clearly distinguished from original evidence at all times.

🔴 **PARTIALLY RESOLVED — CLIENT CONFIRMATION REQUIRED:** A retention-policy-plus-user-deletion-control direction is now confirmed: a defined image/data retention policy will exist, and users will have an appropriate deletion/control capability. Still open: the exact retention duration (no specific period — e.g., 7/30/90 days, 1 year, or indefinite — has been approved), the exact deletion lifecycle, any legal/operational exceptions, and whether deleting originals affects generated derivatives/reports. No retention period is assumed or implied by this document.

---

## 25. Product Analytics / Success Measurement

Metrics that logically support evaluating whether Phase 2 achieved its goals (no numeric targets are assumed or implied):

- Seven-pose completion rate (what proportion of started captures reach 7/7 Valid)
- Pose rejection/retry rate, overall and per pose
- Abandonment rate during capture (and, if observable, at which pose)
- Multi-pose analysis completion rate (successful analyses / attempted analyses)
- Report unlock/completion rate (paid and fully delivered reports / analyses reaching payment)

Any hypothesis that these metrics correlate with improved conversion or willingness-to-pay (per `PHASE2_BRD.md` §3, §6) remains a business hypothesis to be validated with real usage data, not a confirmed figure.

---

## 26. Dependencies

- **Phase 1 stability:** Phase 2 depends on the Phase 1 baseline (authentication, questionnaire, payment, dashboard, report content model) remaining stable and unmodified as the foundation it extends.
- **Resolution of remaining open product decisions (§28):** Scoring meaning, Before/After scope and transformation types, and pre-/post-payment visibility are now resolved. Only the exact image/data retention duration and reconfirmation of the AI-service direction with the client remain to be resolved before those specific areas can be finalized.
- **AI/CV technical feasibility:** Multi-pose analysis, scoring, and Before/After generation depend on technical feasibility work not yet completed, including the already-open Phase 1 AI-hosting feasibility question, now amplified by additional generative workload.
- **Client-provided reference material:** As in Phase 1, client reference material (pose-capture UI reference, sample reports) informs expectations for capture flow and report enrichment.
- **QA readiness:** Adequate testing of pose validation accuracy, image-quality validation, resumability, scoring reproducibility (once methodology exists), and Before/After failure handling before release.

---

## 27. Risks

Carried forward from `PHASE2_REQUIREMENTS_ANALYSIS.md` §17 and `PHASE2_BRD.md` §14, framed at product level:

- **Multi-pose complexity risk** — seven images per analysis substantially increases upload volume, validation workload, and user completion friction versus Phase 1's single photo.
- **Pose validation risk** — incorrect pose classification could degrade downstream analysis and report quality; this is new CV surface area beyond Phase 1's single-known-pose work.
- **Scoring risk** — numeric scoring can become arbitrary or misleading without a documented, reproducible, approved methodology; the score's product meaning is now approved (§15), but this is explicitly why no formula is defined in this PRD.
- **Fairness/bias risk** — facial scoring requires careful treatment of demographic variation, intersecting with Phase 1's already-open ethnicity-based proportion-norm question.
- **AI Before/After risk** — image generation introduces identity-preservation risk, risk of unrelated facial changes, generation failures, added latency/cost, and risk of misleading appearance-outcome expectations despite labelling.
- **Report generation complexity risk** — the enriched report carries substantially more data, imagery, scoring, and generated assets than Phase 1, increasing generation complexity and failure surface.
- **Performance risk** — seven-image CV processing plus enriched LLM report generation plus Before/After generation may significantly increase end-to-end analysis time versus Phase 1.
- **Storage/cost risk** — seven originals plus generated assets plus report-embedded crops represent a substantial storage increase; a retention-policy-plus-user-deletion-control direction is now confirmed, but the exact duration is not yet defined.
- **Non-clinical boundary risk** — scoring and Before/After are new surfaces where clinical-sounding language could inadvertently creep in.
- **Inherited AI-service risk (amplified)** — the already-open question of whether the AI service ultimately used matches what was discussed with the client is amplified by Phase 2's larger generative workload.

---

## 28. Open Product Decisions

A stakeholder decision round has resolved most of the decisions previously listed here. This section now separates what is resolved from what genuinely remains open.

**Resolved by this decision round** (see §15, §16, §9, §19 for full detail):

1. ✅ What the overall score represents to the user (facial harmony, symmetry, proportions, and feature balance, in neutral non-clinical framing).
2. ✅ What each feature-level score represents (a feature-appropriate combination of relevant appearance-analysis factors, not identical across all eleven areas).
3. ✅ Which feature sections receive AI-generated Before/After visualization (selectively, where a meaningful and visualizable cosmetic recommendation exists — not all eleven by default).
4. ✅ Which types of cosmetic transformation are supported in Before/After visualization (conservative cosmetic/appearance-oriented changes only; no broad reshaping, medical, or surgical simulation).
5. ✅ Whether generated Before/After images appear before payment (only as a locked/blurred preview; the full visualization is available only after payment/unlock).
6. ✅ Whether the overall score and feature-level scores are visible before payment (the overall score may be; feature-level scores remain locked until payment/unlock).
7. ✅ Whether the radar/harmony chart is visible before payment (only as a locked/blurred preview; the full chart is available only after payment/unlock).
9. ✅ Whether a user can modify pose images after analysis has started (no — the capture set is immutable once analysis begins; "Start New Analysis" is required for different photos).
10. ✅ (Partially, at the selection-strategy level) The AI model/provider selection approach is confirmed as an evaluation strategy across self-hosted/local and cloud/API options — no specific technology is selected by this decision.

**Partially resolved — client confirmation still required:**

8. 🔴 What image retention and consent expectations apply to the seven pose images and any generated Before/After assets? Confirmed direction: a retention policy will exist, and users will have deletion/control capability. Still open: exact retention duration, exact deletion lifecycle, legal/operational exceptions, and whether deleting originals affects generated derivatives/reports.
11. 🔴 (Inherited from Phase 1) What data retention and consent approach should apply to uploaded facial photos generally — same open item as #8 above, at the general Phase 1 level.

**Still fully open:**

10a. 🔴 (Inherited from Phase 1, amplified) Does the AI service ultimately used match what was discussed with the client by name during scoping — and if not, has this been communicated and reconfirmed? This is a separate client-communication question not resolved by the confirmed selection-strategy approach in item 10 above.

None of these block Phase 2's overall business scope — the remaining items are client-confirmation refinements within an already-confirmed feature set and should not be used to block technical design of the unaffected areas.

---

## 29. Technical Decisions Deferred

Explicitly not decided by this PRD; belong to subsequent architecture, database, API, and scoring-specification work.

✅ **Confirmed at the selection-strategy level only:** Phase 2 must remain model/provider agnostic at the product-requirements level; the actual AI stack (analysis/LLM and image-generation) is selected after evaluating realistic candidate approaches — both self-hosted/local and cloud/API-based — against accuracy/quality, latency, feasibility, cost, scalability, privacy, and operational complexity. This does not approve or select any specific technology, and does not resolve the separate AI-service client-alignment question in §28.

Still entirely undecided:

- Pose-angle tolerance thresholds
- Blur/sharpness thresholds
- Lighting adequacy thresholds
- Framing thresholds
- Pose-estimation/classification implementation
- Multi-view measurement fusion approach
- Scoring formula, weighting, and normalization
- Scoring reference/baseline dataset
- Scoring versioning implementation
- AI analysis/LLM model or provider selection (specific technology)
- Image-generation model/provider selection (specific technology)
- Before/After generation pipeline design
- AI image-generation latency strategy
- Generation failure/retry strategy
- Database schema, table, or column design
- API endpoint or payload design
- Backend service/repository structure
- Frontend component architecture
- Storage architecture changes required for seven originals plus generated assets
- Mobile camera capture implementation
- Performance and cost limits/targets
- Deployment/infrastructure decisions
- Reconciliation of the Cloudflare R2 storage reference against Phase 1 documentation (carried forward from the requirements analysis §2)

---

## 30. Requirements Traceability Matrix

| PHASE2_REQUIREMENTS_ANALYSIS | BR2 (BRD) | P2-FR (this PRD) |
|---|---|---|
| P2-01 (Seven mandatory poses) | BR2-001 | P2-FR-001 |
| P2-02 (Camera + upload) | BR2-002 | P2-FR-002 |
| P2-03 (Any order) | BR2-003 | P2-FR-003 |
| P2-04 (Progress + per-pose state) | BR2-004 | P2-FR-004, P2-FR-005 |
| P2-05 (Automatic pose validation) | BR2-005 | P2-FR-006 |
| P2-06 (Image-quality validation) | BR2-006 | P2-FR-007 |
| P2-07 (Replace/remove/recapture) | BR2-007 | P2-FR-008, P2-FR-009, P2-FR-010 |
| P2-08 (Resumable capture) | BR2-008 | P2-FR-011 |
| P2-09 (Unchanged questionnaire) | BR2-009 | P2-FR-012 |
| §9 (Multi-pose combined evidence) | — (implied by BR2-010) | P2-FR-013 |
| P2-10 (Enriched 11-feature report) | BR2-010 | P2-FR-014, P2-FR-023 |
| P2-11 (Numeric scoring) | BR2-011 | P2-FR-015, P2-FR-016, P2-FR-017 |
| P2-12 (AI Before/After) | BR2-012 | P2-FR-018 |
| P2-13 (Recommendation boundary) | BR2-013 | P2-FR-019 |
| P2-14 (Phase 1 system preservation) | BR2-014 | P2-FR-020 |
| §15 P1 items (crops, overlays) | — (referenced in BRD §16 as not-yet-fixed P1) | P2-FR-021, P2-FR-022 |
| §6 (Post-analysis capture-set immutability) | BR2-007 | P2-FR-024 |

**Confirmation:** BR2-001 through BR2-014 are each represented above; no BR2 requirement is unmapped. P2-FR-024 is a new functional requirement added in this update to represent the newly confirmed capture-set immutability decision; it does not renumber or displace any existing P2-FR ID.

---

## 31. PRD Exit Criteria

This PRD distinguishes two levels of readiness. Resolving every Open Product Decision in §28 is **not** a blocker for all Phase 2 technical design — only for the specific areas each decision affects.

### 31.1 Technical Design Readiness

Technical design work may begin for requirements that are already confirmed, are unaffected by unresolved product decisions, and are traceable from Requirements Analysis → BRD → PRD. This level of readiness is met once:

1. All confirmed (✅) requirements from `PHASE2_REQUIREMENTS_ANALYSIS.md` are represented in §8–§20 above. *(Verified — see §30.)*
2. BR2-001 through BR2-014 are each traceable to at least one P2-FR requirement. *(Verified — see §30.)*
3. No Phase 1 preserved feature has been redesigned in this document. *(Verified — see §17.)*
4. The seven poses and eleven feature areas are named consistently throughout. *(Verified.)*
5. Scoring is defined as a capability without a methodology being invented. *(Verified — see §15.)*
6. AI Before/After is defined as a capability without an image-generation technology being invented. *(Verified — see §16.)*
7. Recommendations remain general/cosmetic/non-clinical throughout. *(Verified — see §16, §19, §23.)*

Technical design for unaffected, confirmed Phase 2 requirements may begin once the above traceability and consistency checks pass — for example: seven-pose capture, any-order capture, progress tracking, pose validation requirements, image-quality validation requirements, resumable capture, the multi-pose analysis concept, and preservation of Phase 1 functionality.

### 31.2 Implementation Readiness for Open Areas

Following the completed stakeholder decision round, the meaning of the overall and feature-level scores, scoring/Before-After payment visibility, Before/After feature-section coverage and transformation scope, and post-analysis pose modification behavior are now confirmed (§15, §16, §9, §19) and are no longer blocked from implementation planning on product-meaning grounds alone. (The detailed scoring *calculation methodology* still requires `PHASE2_SCORING_SPEC.md`, and no image-generation technology has been selected — see §29.)

Implementation behavior must still **not** be finalized for areas that depend on the remaining unresolved Open Product Decisions (§28):

- Exact image/data retention duration and deletion lifecycle (§24, §28 item 8/11)
- Reconfirmation of the AI-service direction with the client (§28 item 10a)

Implementation behavior for privacy/retention-dependent data handling, and any implementation choice premised on which AI service is ultimately used, must not be finalized until these remaining items are resolved with the client.

---

## 32. Next Documentation

The following are recommended next steps. **None of these documents are created by this PRD.**

- Resolve the Open Product Decisions in §28 with the client/stakeholders.
- `PHASE2_SCORING_SPEC.md` — dedicated scoring methodology specification, once score meaning is approved (§15).
- Phase 2 updates to `ARCHITECTURE.md` — CV pipeline for seven pose-tagged inputs, pose-validation surface area, image-generation component, LLM-hosting feasibility.
- Phase 2 updates to `DATABASE.md` — pose-type dimension on uploaded images, multi-pose-derived measurement schema, scoring fields, Before/After asset entities.
- Phase 2 updates to `API_SPEC.md` — per-pose upload semantics, progress/replace endpoints, scoring and Before/After generation status endpoints.
- Phase 2 updates to `REPORT_DESIGN_SPEC.md`, `REPORT_TEMPLATE.md`, and `REPORT_DATA_MAPPING.md` — visual and content-model extensions for multi-pose evidence, scoring, and Before/After.
- Phase 2 updates to `TASKS.md` — new task phases for capture-flow rework, multi-pose analysis pipeline, scoring implementation, and Before/After generation.
- Phase 2 updates to `TESTING_PLAN.md` — coverage for pose validation, image-quality validation, resume behavior, scoring reproducibility, and Before/After failure handling.

---

*This PRD defines Phase 2 product requirements only. It does not define database schema, API design, backend/frontend architecture, CV algorithms, LLM/image-generation model selection, infrastructure, or scoring formulas. It does not modify any Phase 1 documentation or codebase. It extends, and is subordinate in authority to, `PHASE2_REQUIREMENTS_ANALYSIS.md` and `PHASE2_BRD.md` wherever a conflict might arise.*
