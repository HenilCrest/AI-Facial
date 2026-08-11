# Business Requirements Document (BRD)
## AI-Powered Facial Analysis Platform — Phase 2

---

## 1. Document Information

| Field | Detail |
|---|---|
| **Document Name** | PHASE2_BRD.md — Business Requirements Document, Phase 2 |
| **Version** | 1.0 |
| **Status** | Draft — Pending Client Approval |
| **Author** | Business Analysis & Product Team |
| **Date** | August 4, 2026 |
| **Intended Audience** | Client / Business Owner (Jay Michaels), Business Stakeholders, Product Owner, Development Team, QA Team, Future Operations Team |
| **Source Baseline** | `PHASE2_REQUIREMENTS_ANALYSIS.md` (finalized requirements baseline) |
| **Depends On** | `BRD.md` (Phase 1 — remains the unmodified, current baseline this document extends) |

**Legend:** ✅ Confirmed · 🔵 Recommendation / design consideration · 🔴 Open / unresolved (carried forward from the source baseline where applicable)

---

## 2. Executive Summary

**Business idea:** Extend the existing Phase 1 AI-powered facial analysis platform from a single-photo experience into a multi-pose, evidence-rich analysis experience — replacing the one-photo upload with a mandatory seven-pose guided capture, and using that richer visual evidence to produce a substantially more detailed report, complete with numeric scoring and AI-generated Before/After visualization.

**Business need:** Having validated the core "questionnaire → upload → analysis → payment → report" experience in Phase 1, the client wants to increase the perceived value, credibility, and depth of the paid report — moving it closer to the quality bar of expert-reviewed reference reports — without reintroducing manual human review.

**High-level solution:** A guided seven-pose photo capture flow (front, left profile, right profile, left 45°, right 45°, smile, top of head) supporting both camera capture and file upload, automatic pose and image-quality validation, a multi-pose analysis pipeline covering the same eleven confirmed feature areas, numeric overall and feature-level scoring with a visual chart, AI-generated Before/After visualizations tied to recommendations, and continued use of the existing (unchanged) 23-question questionnaire, authentication, Stripe payment gating, and dashboard.

**Expected outcome:** A materially richer, higher-perceived-value paid report — built on the proven Phase 1 foundation — that increases the report's credibility and differentiation versus the single-photo Phase 1 experience, while preserving everything about Phase 1 that already works (account system, questionnaire, payment gating, dashboard).

---

## 3. Business Background

**Current situation:** Phase 1 delivered a working MVP that proves the end-to-end "questionnaire → single-photo upload → AI analysis → payment → report" experience. That baseline is complete and unmodified going into Phase 2 (see `BRD.md`).

**Existing problem:** A single front-facing photo materially limits what the AI analysis can credibly assess. Several feature areas that matter most to users and to comparison against expert-reviewed reference reports — nose projection, jawline definition, chin projection, ear visibility, cheekbone contour — are difficult or impossible to assess reliably from one frontal image alone.

**Market opportunity:** A multi-angle, evidence-based analysis with visible scoring and Before/After visualization narrows the credibility gap between the AI-automated product and the expert-reviewed services it is positioned against, while remaining a fully self-service, non-clinical experience.

**Why this product is needed now:** With Phase 1's core mechanics validated, the client wants to invest in report depth and perceived value next, on the hypothesis that these are meaningfully tied to willingness to pay and to differentiation from other facial-analysis offerings — before pursuing broader feature expansion (assistant, marketing, additional payment methods, etc.). 🔴 This link between report depth and conversion/willingness-to-pay is a business hypothesis to be validated with real usage data, not a confirmed figure.

---

## 4. Business Problem Statement

**Problems users currently face (Phase 1 baseline):**
- A single frontal photo cannot support credible analysis of profile-dependent features (nose, jaw, chin, neck-jaw transition) or features not visible from the front at all (ears, crown/hair coverage).
- The report currently has no numeric, comparable scoring — users have no simple, visual way to gauge overall or feature-level standing.
- The report offers no visualization of potential cosmetic improvement, which limits how tangible the recommendations feel.

**Why the current (Phase 1) solution is insufficient for this next stage:**
- Single-photo analysis caps the achievable depth and credibility of the report regardless of how much the underlying AI/LLM layer improves.
- Without scoring or Before/After visualization, the report is likely less engaging and less shareable relative to expert-reviewed reference material — though this is a hypothesis, not a measured comparison.

**Business impact:**
- Phase 2 is intended to increase the perceived value, usefulness, and differentiation of the paid report through richer multi-angle evidence, scoring, and visualizations. Any impact on conversion or willingness to pay should be treated as a business hypothesis to be validated with real usage data — 🔴 conversion/willingness-to-pay impact: target TBD / requires business validation.
- Without addressing these gaps, the platform risks plateauing in perceived quality even as usage grows.

---

## 5. Business Objectives

| ID | Objective |
|---|---|
| **OBJ2-01** | Replace the Phase 1 single-photo upload with a mandatory, guided seven-pose capture workflow, supporting both camera capture and file upload. |
| **OBJ2-02** | Use the resulting multi-pose evidence to produce a substantially richer, more detailed, more visual facial analysis report, while continuing to cover the same eleven confirmed feature areas. |
| **OBJ2-03** | Introduce numeric facial-analysis scoring (overall and feature-level) with a visual representation, to give users a simple, comparable way to understand their results. |
| **OBJ2-04** | Introduce AI-generated Before/After visualization tied to report recommendations, strictly bounded to general/cosmetic framing. |
| **OBJ2-05** | Preserve and extend — never redesign — the existing Phase 1 systems: authentication, questionnaire, Stripe payment gating, dashboard, and report delivery. |
| **OBJ2-06** | Keep all new capabilities strictly non-clinical: no medical diagnosis, clinical assessment, surgical planning, disease detection, or guaranteed treatment-outcome claims, at any surface (report narrative, scoring, or Before/After framing). |

---

## 6. Business Goals

- Close the credibility gap between the AI-automated report and expert-reviewed reference reports, through multi-angle evidence, scoring, and visualization.
- Increase the perceived value of the paid report, on the hypothesis that this supports conversion and willingness to pay — an outcome to be validated with real usage data, not assumed — without changing the underlying one-time payment model.
- Extend the Phase 1 foundation additively, protecting the development investment already made and avoiding rework of proven systems (auth, payment, dashboard).
- Continue building toward the longer-term vision described in `BRD.md` §7 (a fuller premium AI beauty/personalization platform), with Phase 2 as the next validated step rather than a full realization of that vision.

---

## 7. Project Vision

Phase 2 is the next incremental step toward the long-term vision already recorded in `BRD.md` §7: a leading, credible, self-service alternative to expert-reviewed facial analysis. Phase 1 validated the core mechanics; Phase 2 is intended to validate whether a materially richer analysis (multi-pose evidence, scoring, Before/After visualization) meaningfully improves user-perceived value and conversion, ahead of pursuing the other longer-term directions already on record (conversational assistant, additional payment methods, marketing/conversion tooling, internal review tooling) — none of which are part of this phase.

---

## 8. Stakeholders

| Stakeholder | Role | Interest |
|---|---|---|
| **Client / Business Owner** (Jay Michaels) | Defines business priorities, approves Phase 2 scope and the open product decisions in §18 | High — commercial outcome and report credibility depend directly on this phase |
| **End Users** | Complete the seven-pose capture, consume the enriched report, view scores and Before/After visualization | High — direct beneficiaries and the platform's revenue source |
| **Development Team** | Deliver the confirmed Phase 2 feature set within budget, on the extended Phase 1 foundation | High — directly accountable for delivery |
| **QA Team** | Validate pose capture, validation logic, multi-pose analysis, scoring, and Before/After generation before release | Medium |
| **Product Owner** | Maintain alignment between business goals and delivered scope; resolve the open product decisions in §18 with the client | High |
| **Future Operations Team** | The client's internal team who will operate and continue developing the platform after handoff | High — long-term platform ownership |

---

## 9. Scope

### In Scope (Phase 2 — Confirmed, per `PHASE2_REQUIREMENTS_ANALYSIS.md` §4, §15)

- Seven mandatory guided poses — Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head — replacing the Phase 1 single-photo upload.
- Both camera capture and file upload supported for every pose.
- Poses completable in any order, with visible completion progress and a per-pose state (e.g., Pending, Uploaded/Captured, Validating, Valid, Rejected).
- Automatic pose validation (does the submitted image match the selected pose) and image-quality validation (face detected, one usable face, sharpness, lighting, no material obstruction, framing, required regions visible, overall usability).
- Ability to replace, remove, or re-capture/re-upload any pose before analysis begins.
- Resumable capture progress for the authenticated user across sessions.
- The existing 23-question questionnaire, unchanged, continuing to personalize the analysis.
- A substantially enriched report, still covering the same eleven confirmed feature areas (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears), incorporating multi-angle evidence, clearer explanations, relevant user images per section, structured findings, and continued questionnaire-driven personalization.
- Numeric facial-analysis scoring: an overall score and feature-level scores, with a visual representation of scoring (radar/harmony-style chart in scope). The overall score represents a combination of facial harmony, symmetry, proportions, and feature balance, in neutral, non-clinical, appearance-analysis framing (not a "beauty," "attractiveness," "golden ratio," "medical," or "health" score). Feature-level scores are feature-appropriate rather than identical across all eleven areas. The overall score may be shown before payment; feature-level scores remain locked until payment/unlock, and the full radar/harmony chart is available only after payment/unlock (locked/blurred preview beforehand). The calculation methodology (formula, weighting, normalization, reference baseline, reproducibility, versioning, fairness) is deferred to a separate technical scoring specification now that this product-level meaning is approved. No formula is assumed by this document.
- AI-generated Before/After visualization tied to report recommendations, generated only for feature areas where a meaningful, visualizable cosmetic recommendation exists (not required for all eleven areas), limited to conservative cosmetic/appearance-oriented transformations, and available in full only after payment/unlock (locked/blurred preview beforehand), subject to the constraints in §10 below.
- Recommendations that remain general, cosmetic, and appearance-oriented only.
- Continued, extended use of existing Phase 1 authentication, user ownership, Stripe payment gating, dashboard, report history, and branded downloadable PDF output — none of these are redesigned.

### Out of Scope (Deferred / Not Part of Phase 2)

- Medical diagnosis, clinical assessment, surgical planning, or disease detection, in any report surface, scoring language, or Before/After framing.
- Guaranteed treatment-outcome prediction.
- Phased/staged "treatment protocol" report structures.
- Facial-age estimation.
- Normative/population-comparison reference measurements.
- Any redesign of the 23-question onboarding questionnaire, or new questions.
- Any redesign of the authentication system.
- Any redesign of the Stripe payment system.
- Any redesign of the admin/internal platform, unless independently required by a future decision.
- A second payment method, automated email, or marketing/conversion-tracking capabilities (already deferred in Phase 1 and not reopened here).
- All other items already listed as deferred future opportunities in `BRD.md` §16 that are not explicitly reintroduced above.

All out-of-scope items above reflect the confirmed Phase 2 decision round recorded in `PHASE2_REQUIREMENTS_ANALYSIS.md` §16.

---

## 10. Business Requirements

| ID | Requirement |
|---|---|
| **BR2-001** | Users must complete all seven mandatory poses (Front Face, Left Profile, Right Profile, Left 45°, Right 45°, Smile, Top of Head) before full facial analysis can begin. |
| **BR2-002** | Users must be able to provide each pose via either direct camera capture or file/image upload. |
| **BR2-003** | Users must be able to complete the seven poses in any order. |
| **BR2-004** | Users must be able to see overall capture progress (e.g., "N/7 poses completed") and an understandable state for each individual pose. |
| **BR2-005** | Every submitted pose image must be automatically validated for pose correctness before being accepted. |
| **BR2-006** | Every submitted pose image must be automatically validated for image quality (face detected, one usable face, sharpness, lighting, no material obstruction, framing, required regions visible) before being marked complete. |
| **BR2-007** | Users must be able to replace, remove, or re-capture/re-upload any pose image before analysis begins; removing a previously valid pose must return it to an incomplete state. Once multi-pose analysis has begun, the seven-pose capture set becomes immutable for that analysis; a user who wants different photos must use the existing "Start New Analysis" flow. |
| **BR2-008** | Incomplete pose-capture progress must be resumable by the same authenticated user across sessions. |
| **BR2-009** | The existing 23-question questionnaire must remain unchanged and continue to inform analysis personalization. |
| **BR2-010** | The delivered report must continue to cover all eleven confirmed facial feature areas, enriched with multi-pose evidence, multi-angle observations, clearer explanations, relevant user images, and improved visual presentation. |
| **BR2-011** | The report must include an overall numeric facial-analysis score and appropriate feature-level scores, with a visual representation of scoring. The overall score represents harmony, symmetry, proportions, and feature balance in neutral, non-clinical framing; feature-level scores are feature-appropriate rather than identical across all eleven areas. The overall score may be visible before payment; feature-level scores and the full chart remain locked until payment/unlock. Calculation methodology is deferred to a separate scoring specification (§11). |
| **BR2-012** | The report must include AI-generated Before/After visualization tied to recommendations, with original user images always preserved unmodified and generated images clearly labelled as AI-generated/simulated and never presented as guaranteed outcomes. Before/After is generated only for feature areas with a meaningful, visualizable cosmetic recommendation (not required for all eleven areas), is limited to conservative cosmetic/appearance-oriented transformations, and is available in full only after payment/unlock (locked/blurred preview beforehand). |
| **BR2-013** | All recommendations, scoring language, and Before/After framing must remain general, cosmetic, and appearance-oriented — never medical, clinical, diagnostic, or outcome-guaranteeing. |
| **BR2-014** | Existing Phase 1 authentication, user ownership, Stripe payment gating, dashboard, report history, and branded PDF download must continue to function, extended rather than redesigned to accommodate Phase 2 content. |

---

## 11. Assumptions

- Phase 1 remains the current, unmodified production baseline; Phase 2 is additive to it, not a rebuild.
- The report is assumed to remain fully AI-generated with no human review step, consistent with the Phase 1 assumption in `BRD.md` §11 — an internal review capability remains an explicitly deferred item.
- Numeric scoring is confirmed Phase 2 scope. The product meaning of the overall score (harmony, symmetry, proportions, and feature balance, in neutral non-clinical framing) and of feature-level scores (feature-appropriate combinations of relevant appearance-analysis factors, not identical across all eleven areas) is now confirmed, as is the payment-visibility boundary (overall score may appear before payment; feature-level scores and the full chart only after payment/unlock). Calculation, normalization, weighting, reference/baseline methodology, missing-data handling, reproducibility, versioning, and fairness/bias considerations must still be defined in a separate, dedicated scoring specification before implementation. No formula, weighting scheme, disallowed score label (e.g., "attractiveness score," "beauty score," or "golden ratio score"), or reference baseline is assumed or implied by this document.
- The Phase 1 open item regarding whether the AI service ultimately used matches what was discussed with the client by name during scoping (`BRD.md` §18) is assumed to be amplified, not resolved, by Phase 2's added generative workload (report enrichment plus Before/After generation). The AI implementation selected for Phase 2 should be reconfirmed with the client before delivery, independent of which specific provider, model, or hosting approach is ultimately chosen.
- No formally confirmed delivery date or budget figure for Phase 2 is assumed by this document; those remain client/PM-level decisions outside this BRD's scope.
- Data privacy and consent considerations for facial photos, already open at the Phase 1 level (`BRD.md` §14, §18), are assumed to be more material in Phase 2 given the increase from one photo to seven per analysis, plus generated derivative assets.

---

## 12. Constraints

- **Phase 1 compatibility:** Phase 2 must not require redesigning authentication, the questionnaire, Stripe payment gating, or the dashboard; it must extend these systems.
- **Budget:** As with Phase 1, Phase 2 scope is bounded by whatever budget is agreed directly with the client for this phase; that figure is not defined in this document.
- **Non-clinical boundary:** All Phase 2 content — report narrative, scoring, and Before/After visualization — must remain strictly non-clinical, per §10 (BR2-013) and the source baseline's §13.
- **AI service/client alignment:** The AI implementation used for Phase 2's generative capabilities (enriched report generation, multi-pose analysis support, and Before/After visualization) must be consistent with what has been communicated and agreed with the client; any change in direction must be explicitly reconfirmed with the client before delivery. This document does not select or lock Phase 2 into any specific AI provider, model, image-generation provider, or hosting approach — those remain technical architecture/design decisions outside BRD scope.

---

## 13. Dependencies

- **Phase 1 stability:** Phase 2 depends on the Phase 1 baseline (authentication, questionnaire, payment, dashboard, report content model) remaining stable and unmodified as the foundation it extends.
- **Remaining client decisions (§18):** The score meaning, Before/After scope, and payment-boundary decisions have been resolved by stakeholder decision. Only the exact image/data retention duration and lifecycle, and reconfirmation of the AI-service direction with the client, remain to be resolved before those specific areas can be finalized.
- **AI/CV feasibility:** Multi-pose analysis, scoring, and Before/After generation depend on technical feasibility work not yet completed — including the already-open AI-service/hosting feasibility question inherited from Phase 1, now amplified by additional generative workload. The specific provider, model, and hosting approach are technical design decisions outside this document's scope.
- **Client-provided reference material:** As in Phase 1, the client's reference report and pose-capture UI reference material inform report enrichment and capture flow expectations.
- **Testing and quality assurance:** Adequate validation of pose validation accuracy, image-quality validation, resumability, scoring reproducibility, and Before/After generation failure handling before release.

---

## 14. Risks

| Risk | Business Perspective | Mitigation |
|---|---|---|
| **Multi-pose complexity risk** | Seven images per analysis versus one substantially increases upload volume, validation workload, storage needs, and user completion friction, which could affect completion rates. | Validate the seven-pose flow early with real users; monitor completion drop-off by pose. |
| **Pose validation risk** | Incorrect pose classification could degrade downstream analysis and report quality — this is new CV surface area beyond Phase 1's single-known-pose work. | Build and test pose validation as a dedicated, testable component before it gates the full analysis flow. |
| **Scoring risk** | Numeric scoring can become arbitrary or misleading without a documented, reproducible, versioned methodology, which could damage user trust. | The score's product meaning is now approved (§18); require a dedicated, reviewed scoring specification (`PHASE2_SCORING_SPEC.md`) before any formula, weighting, or calculation is implemented. |
| **Fairness/bias risk** | Facial scoring requires careful treatment of demographic variation; this intersects with Phase 1's already-open ethnicity-based proportion-norm question. | Address fairness considerations explicitly in the scoring specification before implementation, not after. |
| **AI Before/After risk** | Image generation introduces identity-preservation risk, unwanted facial changes, generation failures, added latency/cost, and risk of misleading appearance-outcome expectations despite labelling. | Enforce the confirmed constraints (originals preserved, generated images clearly labelled, never presented as guaranteed outcomes) as hard requirements, not guidelines. |
| **Report generation complexity risk** | The enriched report carries substantially more data, imagery, scoring content, and generated assets than Phase 1, increasing generation complexity and failure surface. | Extend Phase 1's existing report content model additively; avoid introducing a parallel/duplicate content structure. |
| **Performance risk** | Seven-image CV processing plus enriched LLM report generation plus Before/After generation may significantly increase end-to-end analysis time versus Phase 1. | Set explicit performance targets during technical design and test against them before release. |
| **Storage/cost risk** | Seven originals plus generated assets plus report-embedded crops represent a substantial storage increase over Phase 1. A retention-policy-plus-user-deletion-control direction is now confirmed, but the exact duration is not yet defined. | Define the exact retention duration and storage cost estimate as part of technical design, informed by the remaining client decision in §18. |
| **Inherited AI-service risk (amplified)** | The already-open Phase 1 question about whether the AI service ultimately used matches what was discussed with the client is directly amplified by Phase 2's larger generative workload, regardless of which specific technology is eventually selected. | Reconfirm the AI service direction with the client before Phase 2 delivery, as already flagged in `BRD.md` §14 and §18. |
| **Non-clinical boundary risk** | Scoring and Before/After visualization are new surfaces where clinical-sounding language could inadvertently creep in, given the clinical/treatment-protocol language observed in reviewed reference material. | Apply the recommendation-boundary requirement (BR2-013) explicitly to scoring copy and Before/After labelling during content/design review, not just report narrative. |

---

## 15. Success Criteria

- A real user can complete the entire Phase 2 journey — questionnaire, seven-pose capture (any order, resumable), multi-pose analysis, payment, and enriched report with scoring and Before/After visualization — without manual intervention.
- All seven poses are validated for both pose-correctness and image quality before analysis begins, with clear, actionable feedback on rejection.
- The delivered report continues to cover all eleven confirmed feature areas, demonstrably enriched by multi-pose evidence relative to the Phase 1 single-photo report.
- Numeric scoring and its visual representation are presented consistently and are backed by a documented, reproducible methodology.
- Before/After visualization clearly distinguishes generated content from original evidence, is clearly labelled as AI-generated/simulated, and never implies a guaranteed outcome.
- No report surface, scoring language, or Before/After framing reads as medical, clinical, or diagnostic.
- Existing Phase 1 systems (authentication, payment gating, dashboard, PDF download) continue functioning without regression.
- The client reviews and formally accepts the delivered Phase 2 platform against this confirmed scope.

---

## 16. Future Business Opportunities

The following remain candidates for future phases and are explicitly not part of Phase 2 (carried forward from `BRD.md` §16, plus Phase 2-specific items not confirmed in this round):

- A conversational AI assistant allowing users to ask follow-up questions about their own results.
- An internal review capability allowing the client's team to adjust reports before they reach the user, alongside a fuller internal dashboard.
- Support for an additional payment method.
- Automated email communications tied to key steps in the user journey.
- Marketing and conversion-tracking capabilities.
- Subscription or recurring billing models.
- Facial-age estimation.
- Normative/population-comparison reference measurements.
- Phased/staged "treatment protocol" report structures.
- Feature-specific image crops and geometry/annotation overlays beyond what is confirmed as P1 in the source baseline — exact form not yet fixed.

Each of these represents a candidate for a future phase and would require its own scope and budget agreement before development begins.

---

## 17. Business Timeline

| Phase | Description |
|---|---|
| **Phase 2 — Requirements & Scope Confirmation** | Client and development team align on the confirmed Phase 2 feature set per `PHASE2_REQUIREMENTS_ANALYSIS.md`. *(This document is part of that step.)* |
| **Phase 2 — Product Decisions** | The open product decisions in §18 are resolved with the client, feeding PRD-level acceptance criteria. |
| **Phase 2 — Technical Design** | Architecture, database, API, and scoring-specification design work addresses the technical decisions explicitly deferred by the source baseline. |
| **Phase 2 — Development** | The confirmed Phase 2 feature set is built on the extended Phase 1 foundation. |
| **Phase 2 — Internal Review** | The completed experience is validated end-to-end before being presented to the client. |
| **Phase 2 — Client Review & Acceptance** | The client reviews the delivered platform against this agreed scope and provides formal acceptance. |
| **Phase 2 — Launch** | The enriched platform is made available for real use. |

*No specific calendar dates have been formally confirmed for Phase 2; this timeline mirrors the Phase 1 structure in `BRD.md` §17.*

---

## 18. Open Business Questions

A stakeholder decision round has now resolved most of the questions previously listed here. Resolved items are summarized first, followed by what genuinely remains open.

**Resolved by this decision round** (see `PHASE2_REQUIREMENTS_ANALYSIS.md` §11, §12, §6, §19 for full detail):

- What the overall score represents to the user (facial harmony, symmetry, proportions, and feature balance, in neutral non-clinical framing).
- What each feature-level score represents (a feature-appropriate combination of relevant appearance-analysis factors — not identical across all eleven areas).
- Which feature sections receive AI-generated Before/After visualization (selectively, where a meaningful and visualizable cosmetic recommendation exists — not all eleven by default).
- Which types of cosmetic transformation are supported in Before/After visualization (conservative cosmetic/appearance-oriented changes only; no broad reshaping, medical, or surgical simulation).
- Whether generated Before/After images appear before payment (only as a locked/blurred preview; the full visualization is available only after payment/unlock).
- Whether the overall score and feature-level scores are visible before payment (the overall score may be; feature-level scores remain locked until payment/unlock).
- Whether the radar/harmony chart is visible before payment (only as a locked/blurred preview; the full chart is available only after payment/unlock).
- Whether a user can modify pose images after analysis has started (no — the seven-pose capture set becomes immutable once analysis begins; the user must use "Start New Analysis" for different photos).
- The AI model/provider *selection approach* (evaluate candidate approaches — both self-hosted/local and cloud/API-based — against accuracy, quality, latency, feasibility, cost, scalability, privacy, and operational complexity; no specific technology is selected by this decision).

**Partially resolved — client confirmation still required:**

- 🔴 What image retention and consent expectations apply to the seven pose images and any generated Before/After assets? Confirmed direction: a retention policy will exist, and users will have deletion/control capability. Still open: exact retention duration, exact deletion lifecycle, legal/operational exceptions, and whether deleting originals affects generated derivatives/reports.

**Still fully open**, carried forward from Phase 1 (`BRD.md` §18) and directly relevant to Phase 2's larger generative workload:

- Does the AI service ultimately used to generate the analysis match what was discussed with the client by name during scoping — and if not, has this been communicated and reconfirmed? (The selection-strategy approach above does not resolve this separate client-communication question.)

---

## 19. Approval Section

| Role | Name | Signature | Date |
|---|---|---|---|
| **Business Owner** | | | |
| **Client** | Jay Michaels | | |
| **Product Owner** | | | |
| **Project Manager** | | | |

---

*This document reflects the confirmed Phase 2 business scope as understood from `PHASE2_REQUIREMENTS_ANALYSIS.md`, the finalized Phase 2 requirements baseline. It extends, and does not modify, the Phase 1 `BRD.md`. It should be revisited as the Open Business Questions in Section 18 are resolved.*
