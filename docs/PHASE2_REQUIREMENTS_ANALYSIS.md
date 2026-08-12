# PHASE2_REQUIREMENTS_ANALYSIS.md
### AI Facial Analysis Platform — Finalized Phase 2 Requirements Baseline

**Status:** Finalized requirements baseline, ready to inform Phase 2 BRD/PRD
**Legend:** ✅ Confirmed · 🔵 Recommendation / design consideration · 🔴 Open / unresolved

---

## 1. Document Purpose and Authority

This document is the finalized Phase 2 **requirements analysis** for the AI Facial Analysis Platform. It supersedes the earlier draft of `PHASE2_REQUIREMENTS_ANALYSIS.md` and incorporates a completed round of stakeholder decisions.

- Phase 1 remains the existing, unmodified baseline. Nothing in this document alters Phase 1 behavior, code, or documentation.
- This document does **not** define implementation architecture, database schema, API design, or task breakdown. Those are separate, later work products.
- The confirmed requirements in this document are the authoritative input for the upcoming Phase 2 BRD and PRD process. Anything marked ✅ Confirmed here should be treated as settled scope going into that process; anything marked 🔴 is not.
- No `PHASE2_VISION_REFERENCE.md`, Phase 2 BRD, Phase 2 PRD, Phase 2 Architecture, Phase 2 Database, Phase 2 API spec, or Phase 2 TASKS document exists or was reviewed to produce this document. The only Phase 2 input available was the prior draft of this file (itself derived from a stated confirmed-direction summary and two reference artifacts: a pose-capture UI screenshot and a MyFace/CrestTwo sample report) plus a new set of stakeholder decisions provided directly.

---

## 2. Phase 1 Baseline

Summarized only where relevant to Phase 2:

| Capability | Phase 1 State |
|---|---|
| Authentication | ✅ Required before questionnaire/analysis |
| Onboarding questionnaire | ✅ 23 questions, branching logic, answers stored as JSONB, used as AI prompt context |
| Photo capture | ✅ Single guided photo upload with an on-screen validation checklist (lighting, angle, framing) |
| CV pipeline | ✅ MediaPipe + OpenCV, deterministic landmark/measurement layer, distinct from the generative LLM layer |
| Report structure | ✅ 11 fixed feature areas, always all present regardless of questionnaire answers |
| Report content model | ✅ Single source of truth in `facial_analyses` (`measurements` + `analysis_content`); no independent Report table |
| Payment gating | ✅ Stripe only, one-time payment, webhook-exclusive unlock |
| Dashboard | ✅ Basic, user-owned reports only |
| Output | ✅ Branded downloadable PDF |

**Note carried forward:** Cloudflare R2 is referenced in Phase 2 planning material as existing Phase 1 storage infrastructure, but it is not described that specifically in the Phase 1 documents reviewed for this analysis (which describe storage abstraction generically). This remains a reconciliation item — see §19.

Phase 2 extends this baseline. It does not redesign working Phase 1 functionality unless a confirmed Phase 2 decision explicitly requires it.

---

## 3. Phase 2 Goals

✅ **Goal A — Seven-Pose Guided Facial Capture.** Replace/extend the Phase 1 single-photo upload with a mandatory, guided seven-pose capture workflow.

✅ **Goal B — Enriched Multi-View Facial Analysis/Report.** Use the multi-pose visual evidence to produce a substantially richer, more visual, more detailed facial analysis report, while continuing to cover the same 11 existing feature areas: Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears.

Both goals extend Phase 1's existing product concept rather than replacing it.

---

## 4. Confirmed Phase 2 Scope

The following are ✅ **Confirmed** by explicit stakeholder decision and are authoritative inputs to the Phase 2 BRD/PRD:

| ID | Requirement |
|---|---|
| P2-01 | ✅ All **seven poses are mandatory** — Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head — before full facial analysis can begin |
| P2-02 | ✅ Users can provide each pose via **both** direct camera capture **and** file/image upload |
| P2-03 | ~~✅ Poses may be completed in **any order** (no forced sequence)~~ **Superseded 2026-08-11 (client direction):** poses must be captured in the fixed order Front Face → Left Profile → Right Profile → Left 45° → Right 45° → Smile → Top of Head — see `PHASE2_PRD.md` §21.2, `PHASE2_API_SPEC.md` §6.2, `docs/superpowers/specs/2026-08-11-pose-capture-order-design.md` |
| P2-04 | ✅ The product exposes **completion progress** (e.g., "3/7 poses completed") and an **understandable per-pose state** (e.g., Pending, Uploaded/Captured, Validating, Valid, Rejected) |
| P2-05 | ✅ **Automatic pose validation** is required — the system must verify a submitted image reasonably matches the pose the user selected, and reject/guide the user if it does not |
| P2-06 | ✅ **Image-quality validation** is required for every pose before it is marked complete, covering (at minimum): face detected, exactly one usable face, correct pose, sufficient sharpness, adequate lighting, no material obstruction, appropriate framing, required facial/head regions visible for that pose, and overall usability for downstream analysis |
| P2-07 | ✅ Users can **replace**, **remove**, or **re-capture/re-upload** any pose image before analysis begins; removing a valid image returns that pose to an incomplete state |
| P2-08 | ✅ Incomplete capture progress is **resumable** for the authenticated user across sessions |
| P2-09 | ✅ The existing **23-question questionnaire remains unchanged** in Phase 2 scope and continues to inform report personalization |
| P2-10 | ✅ The report is **substantially enriched**, continuing to cover all 11 existing feature areas, making meaningful use of multi-pose evidence (more detailed feature analysis, multi-angle observations where relevant, clearer explanations, relevant user images per section, feature-specific crops, visual evidence, structured findings, more personalized analysis via questionnaire answers, general/cosmetic recommendations, improved visual presentation, branded downloadable PDF, and clear traceability between visual evidence and report sections) |
| P2-11 | ✅ Phase 2 includes **numeric facial-analysis scoring**: an overall score and appropriate feature-level scores, with visual representation (e.g., radar/harmony-style chart) in scope — methodology to be separately designed (§11) |
| P2-12 | ✅ Phase 2 includes **AI-generated Before/After visualization** tied to report recommendations, under the constraints in §12 |
| P2-13 | ✅ Recommendations remain **general/cosmetic/appearance-oriented only** — see boundaries in §13 |
| P2-14 | ✅ Existing Phase 1 systems — authentication, user ownership, Stripe payment gating, dashboard, report history, report viewing, PDF download — are **preserved and extended**, not redesigned |

---

## 5. Phase 2 User Journey

Requirements-level journey only — no implementation details implied:

```
Authenticated User
  → Start New Analysis
  → Existing 23-Question Questionnaire (unchanged)
  → Seven-Pose Capture (camera or upload, fixed order starting Front Face — 2026-08-11, resumable)
  → Per-Pose Validation (pose correctness + image quality)
  → Multi-Pose Facial Analysis
  → Scoring (overall + feature-level)
  → Rich Report Generation (11 feature areas, multi-angle evidence, crops, scores/chart)
  → AI Before/After Visualization
  → Existing Payment / Unlock Flow (Stripe, unchanged)
  → Report Viewing / Branded PDF Download
  → Dashboard (report history, unchanged)
```

✅ **Confirmed payment-visibility boundary:** The overall score may be shown before payment as part of the pre-payment preview. Feature-level scores, the full radar/harmony chart, and the full Before/After visualization remain locked until payment/unlock; before payment, the radar/harmony chart and Before/After visualization may be shown only as a locked/blurred preview. See §11, §12, and §14 for detail.

---

## 6. Seven-Pose Capture Requirements

- ✅ Seven required poses: Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head.
- ✅ All seven are mandatory; the user cannot proceed to full Phase 2 facial analysis until all seven have been successfully provided **and validated**.
- ✅ Both camera capture and file upload must be supported as input methods for every pose.
- ✅ No forced completion order — poses may be completed in any sequence.
- ✅ Progress must be visible to the user (e.g., "N/7 poses completed") with an understandable state per pose (Pending / Uploaded-Captured / Validating / Valid / Rejected). Exact state-machine modeling is a technical design decision, not defined here.
- ✅ Users can replace, remove, or re-capture/re-upload any pose prior to analysis start; removing a previously valid pose returns it to an incomplete state.
- ✅ Incomplete progress is resumable by the same authenticated user across sessions (e.g., 4/7 completed, user leaves, user returns later and continues from 4/7).
- ✅ **Confirmed:** Once multi-pose analysis has begun, the seven-pose capture set becomes **immutable** for that analysis — the user cannot replace, remove, recapture, or re-upload an individual pose image for that same analysis after analysis has begun. A user who wants to use different photos must use the existing **Start New Analysis** flow to begin a new analysis/capture journey. The existing analysis/report remains historically consistent with the original seven images used to generate it. This applies only *after* analysis begins; before analysis begins, the replace/remove/recapture/re-upload behavior described above remains fully available. No refund/re-payment behavior beyond existing payment behavior is implied by this decision.

---

## 7. Photo Validation Requirements

Two distinct validation concerns, kept separate per the confirmed decisions. Neither section specifies algorithms or numeric thresholds — that is technical design (§19).

**Pose validation (✅ Confirmed requirement):**
The system must verify that a submitted image reasonably corresponds to the pose slot the user selected, and reject with actionable guidance when it does not (e.g., a frontal photo submitted for the "Left Profile" slot must be rejected, not silently accepted).

**Image-quality validation (✅ Confirmed requirement):**
Every pose must pass appropriate quality validation before being marked complete. At the requirements level, this includes:
- Face detected
- Exactly one usable face present
- Correct pose (see pose validation above)
- Sufficient sharpness / not excessively blurred
- Adequate lighting
- Face not materially obstructed
- Appropriate framing
- Required facial/head regions visible for that specific pose
- Image sufficiently usable for downstream analysis

What counts as "sufficient," "adequate," or "materially obstructed" in measurable terms is a technical design decision (§19), not defined here.

---

## 8. Pose-to-Feature Traceability

Requirements-level baseline, not a final CV implementation plan. Technical design may refine exactly which poses and measurements feed each feature, provided the underlying product requirement — that multi-pose evidence materially improves the analysis — is preserved.

| Feature | Relevant Pose(s) | Expected Phase 2 Improvement |
|---|---|---|
| **Hair** | Front + Top of Head | Top of Head adds crown/coverage visibility not available in Phase 1's front-only photo |
| **Brows** | Front + Left/Right 45° (where useful) | 45° views add brow arch depth/projection not visible head-on |
| **Eyes** | Front + Left/Right 45° + Smile (where useful) | Smile adds dynamic information (e.g., lid behavior under expression); 45° adds depth cues not available from a single front photo |
| **Nose** | Front + Left Profile + Right Profile + 45° views (where useful) | Profile views are the primary improvement — nasal angle, contour, and projection are largely unmeasurable from a front-only photo |
| **Cheeks** | Front + Left/Right 45° | 45° views add zygomatic (cheekbone) projection and contour depth |
| **Jaw** | Front + Left/Right Profiles + Left/Right 45° | Profiles are the primary improvement — jawline definition and angle are profile-dependent measurements |
| **Lips** | Front + Smile + Profile views (where relevant) | Smile adds dynamic lip behavior; profile adds projection information |
| **Chin** | Front + Left/Right Profiles | Profile is the primary improvement — chin projection is inherently a profile measurement |
| **Skin** | Multiple usable facial views | Multi-angle coverage reduces single-angle lighting/shadow bias and extends assessment across more of the face |
| **Neck** | Front + Left/Right Profiles | Profile is the primary improvement — jaw-to-neck transition is a profile-dependent measurement |
| **Ears** | Left Profile + Right Profile | Net-new capability — ears are not reliably visible in Phase 1's front-only photo |

---

## 9. Multi-Pose Analysis Requirements

- ✅ The analysis pipeline must treat the seven validated pose images as a **combined evidence set** for each of the 11 feature areas, per the traceability baseline in §8, rather than analyzing each image in isolation.
- ✅ Where multiple poses provide overlapping or complementary information for a feature, the analysis should draw on all relevant available poses rather than defaulting to a single "primary" image, consistent with the confirmed goal of making the report more evidence-based.
- ✅ Analysis only begins once all seven poses are validated (per §6) — there is no confirmed requirement to support partial-pose analysis, since all seven are mandatory.
- 🔴 Exact measurement fusion across multiple views (how conflicting or redundant signals from different poses are reconciled) is a technical design decision, not addressed here.

---

## 10. Enriched Report Requirements

The Phase 2 report must continue to be organized around the same 11 feature areas (no addition or removal of feature areas), and become richer through:

- ✅ More detailed, feature-specific analysis per section, grounded in multi-pose evidence
- ✅ Multi-angle observations surfaced where relevant to a given feature
- ✅ Clearer explanation of findings than Phase 1's single-photo-derived content
- ✅ Relevant user images displayed within each feature section
- ✅ Feature-specific image crops where useful (extends Phase 1's existing Image Guidelines concept in `REPORT_DESIGN_SPEC.md`)
- ✅ Visual evidence presented where useful (e.g., annotated/geometry-style visuals), without specifying exact visual techniques here
- ✅ Structured findings consistent with Phase 1's existing report content model
- ✅ Continued personalization using questionnaire answers (unchanged questionnaire, per P2-09)
- ✅ General/cosmetic recommendations only (see §13 boundaries)
- ✅ Improved overall visual presentation
- ✅ Continued branded, downloadable PDF output
- ✅ Clear traceability between which visual evidence (which pose(s)) supports which report section/finding

This is a content-type expansion of the existing 11-section report, not a new report concept. Exact CV algorithms, LLM prompt design, and visual/layout implementation are not defined here.

---

## 11. Scoring Requirements

✅ **Confirmed capability:** Phase 2 includes numeric facial-analysis scoring:
- An overall facial-analysis score
- Appropriate feature-level scores (aligned to the 11 feature areas, to the extent feature-level scoring makes sense per feature)
- A visual representation of scoring where useful (a radar/harmony-style chart is in scope; exact visual design is not defined here)

✅ **Confirmed — overall score meaning:** The overall score represents a combination of facial harmony, symmetry, proportions, and feature balance, expressed only in neutral, non-clinical, appearance-analysis framing. It must not be labelled or described as a Beauty Score, Attractiveness Score, Golden Ratio Score, Medical Score, or Health Score, unless separately approved in the future. At the product level, the score communicates how the analyzed facial features work together in terms of visual harmony, symmetry, proportional relationships, and balance. This defines **what** the score represents — it does not define **how** the score is mathematically calculated (see below).

✅ **Confirmed — feature-level score meaning:** Feature-level scoring is feature-appropriate rather than forcing an identical scoring concept across all 11 feature areas. A feature score represents an appropriate combination of relevant appearance-analysis factors for that feature — such as harmony, symmetry where applicable, proportional relationships where applicable, feature balance, and presentation/appearance characteristics where appropriate. Not every feature is assumed to use identical inputs (for example, Hair/Skin may require different meaningful signals than Nose/Jaw/Chin). The exact per-feature scoring formula remains undefined here — it belongs to the future `PHASE2_SCORING_SPEC.md`.

✅ **Confirmed — payment visibility:** The overall score may be shown to the user before payment as part of the pre-payment preview/teaser experience. Detailed feature-level scores must remain locked until payment/unlock. Before payment, the radar/harmony-style visualization may be shown only as a locked or blurred/obscured preview and must not expose complete detailed chart data; after successful payment/unlock, the complete visualization becomes available. This preserves, and does not redesign, the existing Stripe/webhook-exclusive unlock mechanism (§14); frontend return from Stripe is not, by itself, sufficient proof of payment.

🔴 **Explicitly not defined here — requires dedicated product/technical design before implementation (future `PHASE2_SCORING_SPEC.md`):**
- The inputs/signals contributing to each score
- Confidence calculations
- Measurement normalization approach
- Reference/baseline methodology (what, if anything, scores are measured against)
- Weighting across signals/features
- Overall-score calculation method
- Handling of unavailable or unreliable measurements
- Reproducibility guarantees
- Score versioning (how scores are affected when methodology changes)
- Fairness/bias considerations across demographic variation
- Whether questionnaire answers influence scores themselves, or only recommendations
- How previously generated scores are handled when the scoring methodology evolves

**This document does not define a scoring formula.** No numeric methodology, weighting scheme, or formula should be treated as decided until a dedicated scoring specification (`PHASE2_SCORING_SPEC.md`) is produced and approved. Because the product meaning of both the overall and feature-level scores is now confirmed above, that scoring specification can now be created (see §20, §22) — it is not created by this document.

---

## 12. AI Before/After Visualization Requirements

✅ **Confirmed:** AI-generated Before/After visualization is in Phase 2 scope, intended to provide visual cosmetic/appearance simulations associated with report recommendations.

✅ **Confirmed constraints:**
- Original user images must always remain preserved, unmodified
- Generated images must be stored separately from originals
- Before and After must be clearly, visibly distinguishable to the user
- Generated images must be labelled as AI-generated / simulated / illustrative
- Generated visuals must not be presented as guaranteed real-world outcomes
- Generated images must remain associated with the correct authenticated user and analysis
- Identity should be preserved as appropriately as technically feasible
- The system should avoid introducing unrelated or unrequested facial changes
- A failed generation attempt must not corrupt the original analysis or report
- The report must be able to clearly distinguish original visual evidence from generated visualization

✅ **Confirmed — feature coverage (selective, not all 11):** AI-generated Before/After visualization is not required for all 11 feature areas. It is generated only for feature areas where there is a meaningful cosmetic/appearance recommendation, the recommendation can reasonably be visualized, the generated visualization provides genuine user value, and the visualization can remain within the non-clinical boundaries in §13. Before/After is not forced for a feature simply because the feature exists in the report. The full written report still covers all 11 feature areas regardless of Before/After eligibility (§10).

✅ **Confirmed — allowed transformation types:** Before/After visualizations may show conservative cosmetic and appearance-oriented changes, which may include (where appropriate): hairstyle/grooming changes, eyebrow styling, facial-hair styling, skin-presentation improvements, other conservative appearance-oriented changes, and subtle feature-level cosmetic visualization where appropriate. The system must avoid broad uncontrolled facial reshaping, unrelated facial changes, medical treatment simulation, surgical outcome simulation, guaranteed treatment-result representation, and disease/clinical correction simulation. Generated results remain AI-generated, simulated, illustrative, and non-guaranteed. Identity preservation remains an important product expectation.

✅ **Confirmed — payment visibility:** Before payment, AI-generated Before/After visualization may be represented only as a locked preview or a blurred/obscured preview — the actual usable/generated visualization must not be fully exposed. After successful payment/unlock, the actual Before/After visualization becomes available. Original/Before and AI-generated/Simulated-After must continue to be clearly distinguished at all times. This does not weaken, and does not redesign, the existing payment gate (§14).

🔴 **Not decided here (technical design):** image-generation model, provider, API vs. local/self-hosted model, diffusion architecture, or supporting infrastructure.

---

## 13. Recommendation Boundaries

✅ **Confirmed:** Recommendations must remain general, cosmetic, and appearance-oriented. Acceptable categories include (non-exhaustively): grooming, hairstyle, eyebrow styling, facial-hair styling, general skincare presentation, clothing/style considerations where relevant, and other non-clinical appearance guidance.

✅ **Confirmed exclusions — Phase 2 must not become:**
- Medical diagnosis
- Clinical assessment
- Surgical planning
- Disease detection
- Guaranteed treatment-outcome prediction

This boundary applies across all Phase 2 surfaces — report narrative, scoring framing, and Before/After visualization framing — and directly addresses a risk identified against Phase 2 reference material during earlier analysis (clinical/treatment-protocol-style language observed in a reviewed sample report). Any report content, scoring language, or Before/After framing that reads as medical or clinical advice is out of scope as confirmed.

---

## 14. Existing Phase 1 Compatibility

Phase 2 must remain compatible with, and extend rather than redesign, the following existing Phase 1 concepts:

| Concept | Phase 2 Treatment |
|---|---|
| Authentication | ✅ Preserved unchanged |
| Logged-in user ownership | ✅ Preserved; extends naturally to pose images, scores, and generated Before/After assets |
| User-specific questionnaire responses | ✅ Preserved unchanged (questionnaire itself unchanged, per P2-09) |
| User-specific uploaded images | ✅ Extended from one image to seven pose-tagged images per analysis |
| User-specific analyses | ✅ Preserved concept; analysis content is enriched (§10, §11, §12) |
| Stripe payment gating | ✅ Preserved unchanged, webhook-exclusive; gating boundary for new content is now confirmed — overall score may appear pre-payment, while feature-level scores, the full radar/harmony chart, and the full Before/After visualization remain locked (locked/blurred preview only) until payment/unlock — see §11, §12 |
| Report unlock | ✅ Preserved unchanged mechanism |
| Dashboard | ✅ Preserved; report history should reasonably reflect enriched Phase 2 content |
| Report viewing / PDF download | ✅ Preserved and extended to render the enriched report content |

---

## 15. Scope Prioritization

**P0 — Core Phase 2 (confirmed, not to be demoted):**
- Seven mandatory poses
- Camera capture
- File upload
- Any-order pose completion
- Pose progress tracking
- Automatic pose validation
- Image-quality validation
- Replace / re-upload / remove
- Resume incomplete capture
- Multi-pose analysis
- Existing questionnaire integration (unchanged)
- Richer analysis of all 11 features
- Overall numeric score
- Appropriate feature-level scoring
- AI-generated Before/After visualization
- Existing authentication/ownership compatibility
- Existing Stripe gating compatibility
- Dashboard/report compatibility
- Branded, enriched PDF report

**P1 — Valuable enhancement (exact form not yet fixed):**
- Radar/harmony chart as the visual representation of scoring (numeric scoring itself is P0; the specific chart implementation is P1)
- Feature-specific image crops per section
- Facial geometry/annotation overlays on report imagery
- Protocol/report metadata header details (extends Phase 1's existing Report Metadata concept)

**P2 — Optional/future (not confirmed for this Phase 2):**
- Any content beyond what is confirmed in §4, including anything resembling a phased/clinical "treatment protocol" structure, normative population-comparison metrics, or facial-age estimation — none of these were confirmed by stakeholder decision and remain excluded per §16

**OPEN — Requires further client confirmation (see §18):**
- Exact image/data retention duration and deletion lifecycle
- Client/stakeholder confirmation of the AI-service direction (self-hosted/local vs. the previously discussed OpenAI/Azure Vision)

---

## 16. Non-Goals / Out of Scope

The following are explicitly **not** part of this confirmed Phase 2 scope unless separately approved in a future decision round:

- Medical diagnosis, clinical assessment, or surgical planning of any kind
- Disease detection
- Guaranteed treatment-outcome prediction
- Phased/staged "treatment protocol" report structures (observed in earlier reference material, explicitly not adopted)
- Facial-age estimation (observed in earlier reference material, not confirmed as part of this Phase 2 decision round)
- Normative/population-comparison reference measurements (observed in earlier reference material, not confirmed)
- Redesign of the 23-question onboarding questionnaire, or addition of new questions
- Redesign of the authentication system
- Redesign of the Stripe payment system
- Redesign of the admin/internal platform, unless independently required by a future decision
- A second payment method, automated email, or marketing/conversion tracking (already deferred in Phase 1 planning and not reopened here)

---

## 17. Risks and Constraints

**Multi-pose complexity.** Seven images per analysis (vs. one in Phase 1) substantially increases upload volume, validation workload, storage requirements, analysis pipeline complexity, and user completion friction.

**Pose validation risk.** Incorrect pose classification (a submitted image accepted into the wrong pose slot, or an ambiguous pose incorrectly validated) could degrade downstream analysis and report quality; this is new, previously unbuilt CV surface area beyond Phase 1's single-known-pose measurement work.

**Scoring risk.** Numeric scoring can become arbitrary or misleading without a documented, reproducible, versioned methodology (§11). This risk is explicitly why no formula is defined in this document.

**Fairness/bias risk.** Facial scoring requires careful treatment of demographic variation and reference baselines; this intersects with Phase 1's already-open question about ethnicity-based proportion-norm calibration in the existing questionnaire (`ONBOARDING_QUESTIONNAIRE_SPEC.md`).

**AI Before/After risk.** Image generation introduces identity-preservation risk, risk of unwanted/unrelated facial changes, generation failures, added latency, added compute/cost, and risk of setting misleading appearance-outcome expectations despite labelling constraints (§12).

**Report generation complexity.** The enriched report carries substantially more data, imagery, scoring content, and generated assets than the Phase 1 report, increasing generation complexity and potential failure surface.

**Performance risk.** Seven-image CV processing, combined with report-generation LLM work and Before/After image generation, may significantly increase end-to-end analysis time relative to Phase 1's single-photo, single-generation pipeline.

**Storage/cost risk.** Seven originals plus generated Before/After assets plus any report-embedded crops represent a substantial storage-volume increase over Phase 1. A retention-policy-plus-user-deletion-control direction is now confirmed at the product level (§18), but the exact retention duration and deletion lifecycle remain open and still need to be resolved before storage/cost planning can be finalized.

**Inherited Phase 1 risk (amplified).** Phase 1's already-open self-hosted-LLM-on-Replit feasibility question, and the unresolved AI-service discussion with the client (OpenAI/Azure Vision vs. self-hosted), are both directly amplified by Phase 2's added generative workload (report narrative enrichment + Before/After generation).

This document identifies these risks for the next design stage; it does not resolve them.

---

## 18. Product Decisions Still Required

Only genuine stakeholder/client/TL decisions — not technical design items. A stakeholder decision round has now resolved the eight product decisions that were previously open here (see the "Resolved" list below); this section now contains only what remains genuinely unresolved.

**Partially resolved — client confirmation still required:**

1. 🔴 **Image/data retention and user control.** Confirmed direction: a defined image/data retention policy will exist, and users will have an appropriate deletion/control capability. Still open: the exact retention duration (no specific period — e.g., 7/30/90 days, 1 year, or indefinite — has been approved), the exact deletion lifecycle, any legal/operational exceptions, whether deleting originals affects generated derivatives/reports, and exact implementation behavior.

**Still fully open:**

2. 🔴 **AI-service client alignment.** Does the AI implementation ultimately used match what was discussed with the client by name during scoping (OpenAI/Azure Vision vs. self-hosted/local), and if not, has this been communicated and reconfirmed? Carried forward from Phase 1. The AI model/provider *selection approach* is now confirmed at the product level (§19) — this alignment question is a separate client-communication item and is not resolved by that confirmation.

**Resolved in this decision round** (see the referenced section for full detail):

- ✅ Overall score meaning (§11)
- ✅ Feature-level score meaning (§11)
- ✅ Before/After feature coverage — selective, not all 11 (§12)
- ✅ Before/After allowed transformation types (§12)
- ✅ Overall score payment visibility (§11)
- ✅ Feature-level score payment visibility (§11)
- ✅ Radar/harmony chart payment visibility (§11)
- ✅ Before/After payment visibility (§12)
- ✅ Post-analysis photo modification / capture-set immutability (§6)
- ✅ AI model/provider selection approach — confirmed as an evaluation strategy, not a specific technology (§19)

None of the remaining open items block Phase 2's overall business scope (see §22) — they are client-confirmation refinements within an already-confirmed feature set.

---

## 19. Technical Design Decisions

Explicitly not product requirements — listed here to keep them separate from §18, not to resolve them.

✅ **Confirmed at the selection-strategy level only:** Phase 2 must remain model/provider agnostic at the product-requirements level. The actual AI stack (analysis/LLM and image-generation) should be selected after evaluating realistic candidate approaches against analysis accuracy/quality, report quality, image-generation quality, latency, infrastructure feasibility, deployment feasibility, cost, scalability, privacy considerations, and operational complexity. Both local/self-hosted and cloud/API-based approaches may be evaluated. This does **not** approve or select any specific technology (e.g., Ollama, Llama, OpenAI, GPT, Gemini, Claude, Azure OpenAI, Stable Diffusion, FLUX, Replicate, Hugging Face, or any other model/provider) — the actual choice remains a technical evaluation/design decision, and the separate client-alignment question in §18 item 2 is not resolved by this confirmation.

Still entirely undecided (this section only tracks that they are undecided, not their resolution):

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
- Storage architecture changes required for seven originals plus generated assets
- Mobile camera capture implementation
- Performance and cost limits/targets
- Reconciliation of the Cloudflare R2 storage reference against Phase 1 documentation (carried forward from §2)

---

## 20. Future Documentation Impact

Impact assessment only — no Phase 1 or Phase 2 documents are modified here.

| Document | Why Phase 2 will affect it |
|---|---|
| `PHASE2_SCORING_SPEC.md` (future, not yet created) | Can now be created — the product meaning of the overall score and feature-level scores is confirmed (§11), which was the prerequisite blocking this document. It will define calculation methodology, inputs/signals, normalization, weighting, aggregation, missing/unreliable-signal handling, reliability/confidence handling, versioning, fairness/bias considerations, and reproducibility. It is not created by this document. |
| **BRD** (future) | Needs a formal Phase 2 business scope section built from §4 and §15 of this document |
| **PRD** (future) | Needs Phase 2 feature definitions, acceptance criteria, and MoSCoW-style prioritization built from §4–§15 |
| `PROJECT_OVERVIEW.md` | High-level user journey needs a "Photo Upload" → "Seven-Pose Capture" revision reflecting §5 |
| `ARCHITECTURE.md` | CV pipeline must handle seven pose-tagged inputs instead of one; new pose-validation surface area; image-generation component is new; already-open LLM-hosting feasibility question becomes more urgent |
| `DATABASE.md` | Needs a pose-type dimension on uploaded images; `facial_analyses` content schema needs to accommodate multi-pose-derived measurements and numeric scores; new storage entities for generated Before/After assets |
| `API_SPEC.md` | Upload endpoints need per-pose semantics (slot identity, replace, progress); new endpoints likely needed for scoring and Before/After generation status |
| `REPORT_DESIGN_SPEC.md` | Existing Image Guidelines concept extends to pose-sourced crops and any new visual elements (chart, Before/After pairing) |
| `REPORT_TEMPLATE.md` | Content logic extends per §10; scoring (§11) and Before/After (§12) introduce new content types beyond Phase 1's existing structure |
| `REPORT_DATA_MAPPING.md` | Needs new field-path definitions for multi-pose evidence, scores, and generated asset references |
| `TASKS.md` | New task phases needed for capture-flow rework, multi-pose analysis pipeline, scoring implementation, and Before/After generation |
| `TESTING_PLAN.md` | Needs new coverage for pose validation, image-quality validation, resume behavior, scoring reproducibility, and Before/After generation failure handling |
| `CLAUDE.md` | Authority hierarchy likely needs a pointer to this finalized document as the current Phase 2 requirements source |

---

## 21. Requirements Traceability Summary

| Requirement | Status | Source |
|---|---|---|
| Seven mandatory poses | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Camera capture + file upload, both supported | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Any-order pose completion | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Progress tracking + per-pose state | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Automatic pose validation | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Image-quality validation | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Replace / remove / re-upload | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Resumable capture | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Questionnaire unchanged | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision; Existing Phase 1 baseline |
| Richer 11-feature report | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Numeric scoring (overall + feature-level) | ✅ Confirmed capability + score meaning + payment visibility / 🔴 calculation methodology open | Stakeholder-confirmed Phase 2 decision |
| Radar/harmony chart | ✅ Confirmed as in-scope visualization + payment visibility (locked/blurred pre-payment) / 🔵 exact visual design open | Stakeholder-confirmed Phase 2 decision |
| AI Before/After visualization | ✅ Confirmed capability + selective feature coverage + transformation scope + payment visibility / 🔴 model/provider technology open | Stakeholder-confirmed Phase 2 decision |
| Post-analysis capture-set immutability | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Retention policy + user deletion control (direction) | ✅ Confirmed direction / 🔴 exact duration & lifecycle open | Stakeholder-confirmed Phase 2 decision (partial) |
| AI model/provider selection approach | ✅ Confirmed (evaluation strategy) / 🔴 specific technology + client alignment open | Stakeholder-confirmed Phase 2 decision (partial) |
| Recommendation boundary (general/cosmetic only) | ✅ Confirmed | Stakeholder-confirmed Phase 2 decision |
| Feature-specific image crops | 🔵 Recommendation (P1) | Existing PHASE2_REQUIREMENTS_ANALYSIS observation |
| Geometry/annotation overlays | 🔵 Recommendation (P1) | Existing PHASE2_REQUIREMENTS_ANALYSIS observation |
| Facial-age estimation | ❌ Not in scope | Existing PHASE2_REQUIREMENTS_ANALYSIS observation; not confirmed |
| Phased "treatment protocol" structure | ❌ Not in scope | Existing PHASE2_REQUIREMENTS_ANALYSIS observation; not confirmed |
| Normative/population-comparison measurements | ❌ Not in scope | Existing PHASE2_REQUIREMENTS_ANALYSIS observation; not confirmed |
| Existing auth/ownership/payment/dashboard compatibility | ✅ Confirmed preserved | Existing Phase 1 baseline |

---

## 22. Readiness for BRD/PRD

**This document is sufficiently stable to proceed to Phase 2 BRD creation.**

All core capability decisions — the seven-pose capture model, its validation and state-management requirements, questionnaire continuity, report enrichment, numeric scoring as a capability, AI Before/After visualization as a capability, the recommendation boundary, and Phase 1 compatibility — are ✅ Confirmed and internally consistent with each other and with the preserved Phase 1 baseline.

The remaining items in §18 (Product Decisions Still Required) — exact retention duration/lifecycle and AI-service client alignment — are client-confirmation refinements *within* this confirmed scope, not blockers to BRD-level business scope definition. Because the product meaning of both the overall and feature-level scores is now confirmed (§11), `PHASE2_SCORING_SPEC.md` is also now ready to be created as a follow-on technical work product; it is not created by this document.

The items in §19 (Technical Design Decisions) are correctly out of scope for BRD/PRD and belong to the subsequent architecture, database, API, and scoring-specification design work — none of them are prerequisites for defining Phase 2's business scope.

---

*This document is a requirements-analysis artifact only. It does not modify Phase 1 documentation, does not define Phase 2 architecture, database schema, or APIs, and does not begin implementation.*
