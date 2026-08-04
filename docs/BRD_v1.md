# Business Requirements Document (BRD)
## AI-Powered Facial Analysis Platform — Phase 1 (MVP)

---

## 1. Document Information

| Field | Detail |
|---|---|
| **Document Name** | BRD.md — Business Requirements Document |
| **Version** | 1.0 |
| **Status** | Draft — Pending Client Approval |
| **Author** | Business Analysis & Product Team |
| **Date** | July 27, 2026 |
| **Intended Audience** | Client / Business Owner (Jay Michaels), Business Stakeholders, Product Owner, Development Team, QA Team, Future Operations Team |

---

## 2. Executive Summary

**Business idea:** An AI-powered, self-service facial analysis platform where a user completes a short personalization questionnaire, uploads a facial photo, and receives an AI-generated facial analysis report — conceptually modeled on the client's reference platform, Qoves.com.

**Business need:** The client wants to validate, quickly and with a limited initial investment, whether an automated version of this experience can be turned into a real, sellable product — without relying on the manual, expert-reviewed process that comparable services use today.

**High-level solution:** A guided onboarding questionnaire, a photo upload step with on-screen guidance to ensure a usable image, an AI-generated analysis personalized using the user's questionnaire answers, a report covering multiple facial feature areas, a one-time payment required to unlock the full report, a downloadable version of the report, and a basic dashboard for users to revisit past reports.

**Expected outcome:** A working Phase 1 MVP that proves the full "questionnaire → upload → analysis → payment → report" experience with real users, generates initial revenue, and gives the client's own team a foundation they can continue building on independently.

---

## 3. Business Background

**Current situation:** The client is building a new startup product and does not yet have an existing platform, user base, or validated demand. The client has referenced Qoves.com as the closest existing example of the kind of facial analysis experience they want to offer.

**Existing problem:** Services comparable to the client's reference point typically involve a human expert reviewing a submitted photo and preparing the final report. This is the accepted approach in the space today, but it comes with real limitations for anyone trying to offer the service quickly, affordably, and at scale.

**Market opportunity:** There is an opportunity to offer a faster, lower-cost, self-service alternative to expert-reviewed facial analysis, provided the AI-generated experience is compelling enough for users to pay for.

**Why this product is needed now:** The client wants to test this opportunity directly with real users and real payments, rather than investing further before knowing whether an AI-automated approach is commercially viable.

---

## 4. Business Problem Statement

**Problems users currently face:**
- Detailed facial analysis is typically only available through services that rely on a human expert to review and prepare the report, making it slower and more expensive to access.
- Users interested in this kind of personalized insight have limited affordable, instant, self-service alternatives.

**Why existing solutions are insufficient:**
- A manually-reviewed process is difficult to offer instantly or affordably to a large number of users, which limits how quickly demand for this type of product can be tested or served at scale.

**Business impact:**
- Without a faster, lower-cost alternative, the client cannot validate or grow a facial-analysis product beyond a small number of manually-served users.
- The absence of a self-service option represents a missed opportunity to reach price-sensitive or time-sensitive users who would otherwise be interested.

---

## 5. Business Objectives

| ID | Objective |
|---|---|
| **OBJ-01** | Deliver a working Phase 1 MVP within the agreed budget and as quickly as reasonably achievable. |
| **OBJ-02** | Enable a real user to complete the entire journey — questionnaire, photo upload, analysis, payment, and report — without manual intervention from the business or development team. |
| **OBJ-03** | Ensure the full report is accessible only after a completed payment, 100% of the time, with no exceptions. |
| **OBJ-04** | Reduce dependence on manual, expert-reviewed facial assessment by replacing it with an automated, self-service alternative. |
| **OBJ-05** | Provide a foundation the client's own team can continue developing independently after handoff, without ongoing dependency on the original development team. |
| **OBJ-06** | Establish a real-world baseline for user completion and payment conversion behavior, to inform whether further investment in the product is warranted. |

---

## 6. Business Goals

- Establish the platform as a credible, self-service alternative to premium, expert-reviewed facial analysis services.
- Generate direct, monetized revenue through paid, AI-generated facial analysis reports.
- Build a foundation that can expand over time into a broader premium AI beauty and personalization service — including future capabilities such as visual style recommendations, a conversational assistant for users to ask about their own results, and expanded payment and communication options — once the core product is validated.
- Grow from a single, lean MVP into a scalable business that the client's own team can operate and evolve.

---

## 7. Project Vision

The long-term vision is to become a leading self-service alternative to expert-reviewed facial analysis — starting with a deliberately lean, validation-focused MVP and expanding, based on demonstrated user demand, into a fuller personalization and engagement platform. The client has expressed interest in this fuller platform, including AI-generated visual previews, conversational follow-up features, an internal review capability for the client's team, and broader payment and marketing capabilities. These represent long-term direction only and are not part of the current confirmed scope.

---

## 8. Stakeholders

| Stakeholder | Role | Interest |
|---|---|---|
| **Client / Business Owner** (Jay Michaels) | Defines business priorities, provides reference material, approves scope and delivery | High — the commercial outcome depends directly on this product |
| **End Users** | Complete the questionnaire, upload a photo, pay for, and consume the report | High — direct beneficiaries and the platform's revenue source |
| **Development Team** | Deliver the agreed Phase 1 feature set within budget | High — directly accountable for delivery |
| **QA Team** | Validate the end-to-end user journey and payment-gating integrity before release | Medium |
| **Product Owner** | Maintain alignment between business goals and what gets delivered, protect agreed scope boundaries | High |
| **Future Operations Team** | The client's internal team who will take over ongoing operation and development after handoff | High — long-term platform ownership |

---

## 9. Scope

### In Scope (Phase 1 — Confirmed)

- User authentication (sign up, sign in, sign out). A user account is required before starting the analysis workflow; the public landing page remains accessible without one.
- A guided onboarding questionnaire (23 questions, with branching logic) used to personalize the analysis.
- A photo upload step, guided by an on-screen validation checklist, to help users submit a usable image.
- An AI-generated facial analysis that takes both the photo and the user's questionnaire answers into account, so results are personalized rather than photo-only.
- A structured report covering eleven confirmed facial feature areas: Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, and Ears.
- A one-time payment required before the full report is unlocked; a limited preview may be shown beforehand.
- A downloadable, branded version of the unlocked report.
- A basic user dashboard for viewing and re-downloading previously generated reports.
- Delivery in a form the client's own team can directly continue developing, without specialized onboarding into the original implementation.

### Out of Scope (Deferred / Not Part of Phase 1)

- AI-generated hairstyle recommendation previews.
- AI-generated outfit recommendation previews.
- AI-generated aging simulation previews.
- A conversational assistant allowing users to ask follow-up questions about their own results.
- An internal review capability allowing the client's team to adjust reports before they reach the user.
- A full internal dashboard exposing complete underlying data across all users (only a basic, user-facing report dashboard is in scope now).
- A second payment method beyond the one confirmed for Phase 1.
- Automated email communications (e.g., confirmations, report-delivery notices).
- Marketing and conversion-tracking capabilities.
- Subscription or recurring billing models.
- Multi-language support and native mobile applications.

All out-of-scope items above align with what was explicitly discussed with the client and deferred to a future phase, or excluded during the agreed scope negotiation.

---

## 10. Business Requirements

| ID | Requirement |
|---|---|
| **BR-001** | Users must be able to complete a guided onboarding questionnaire with branching logic before analysis begins. |
| **BR-002** | Users must be able to upload a facial photo, guided by an on-screen validation checklist to help ensure the image is usable. |
| **BR-003** | Users must receive a facial analysis that reflects both their uploaded photo and their questionnaire answers. |
| **BR-004** | The report delivered to users must cover all eleven confirmed facial feature areas. |
| **BR-005** | Payment must be successfully completed before the full report is unlocked. |
| **BR-006** | Users may be shown a limited preview of the report before payment, to encourage conversion. |
| **BR-007** | Users must be able to download their unlocked report. |
| **BR-008** | Users must be able to access a personal dashboard to view previously generated reports. |
| **BR-009** | Users must be able to re-download a previously purchased report at any time after purchase. |
| **BR-010** | Only the user who generated and paid for a report may access it. |
| **BR-011** | The delivered platform must be structured so the client's own team can continue developing it without depending on the original development team. |
| **BR-012** | The complete user journey — questionnaire through report delivery — must function without manual intervention from the business or development team. |
| **BR-013** | Users must create an account or sign in before starting the questionnaire, upload, analysis, payment, or report steps. The public landing page remains accessible without an account. |
| **BR-014** | All questionnaire, image, analysis, payment, and report data must be owned by and traceable to the authenticated user who created it, never a client-supplied identifier. |

---

## 11. Assumptions

- No formally confirmed delivery date exists for the current agreed scope; only informal urgency ("as fast as possible") has been expressed by the client.
- The report is assumed to be fully AI-generated with no human review or editing step in this phase, since no such step was confirmed — an internal review capability is an explicitly deferred item.
- The user dashboard is assumed to be limited to a user viewing and downloading their own past reports, not a full internal view of all underlying data across users.
- ✅ **Confirmed (supersedes the prior open assumption):** A full account system (sign up/sign in) is required, not a lighter-weight session-only mechanism. This resolves the open question previously listed in §18.
- A specific AI service for generating the analysis content was discussed with the client by name during scoping. Whichever approach is ultimately used, it should be explicitly reconfirmed with the client before delivery, so expectations about analysis quality and behavior stay aligned with what was discussed.
- No specific conversion rate, revenue target, or pricing model beyond "one-time payment" has been confirmed; success in this phase will be evaluated primarily on functional completion and real-user validation.
- The specific markets and currencies the platform needs to support for payment have not been confirmed.

---

## 12. Constraints

- **Budget:** Phase 1 is bounded by a fixed price agreed directly with the client, which limits the feature set to what is defined in Section 9.
- **Timeline:** The client has repeatedly expressed a strong preference for the fastest possible delivery; no formally confirmed delivery date exists for the current agreed scope.
- **MVP limitations:** The current phase is deliberately narrow, focused on proving the core "questionnaire → analysis → payment → report" experience rather than delivering a fully-featured platform.
- **External services:** Core functionality depends on third-party services outside the project's control, including a payment provider and an AI analysis service.
- **Client decisions:** Certain foundational decisions (including the platform's underlying technology direction and hosting approach) have already been made by the client and development team and are not open for renegotiation within this document.

---

## 13. Dependencies

- **Client approval:** Timely client review and sign-off on scope, reference materials, and expected report structure.
- **Questionnaire completion:** The analysis step depends on the user having completed the onboarding questionnaire.
- **Photo submission:** The analysis step depends on the user having submitted a usable, validated photo.
- **Payment provider:** Continued availability and correct functioning of the confirmed payment provider.
- **AI analysis service:** Continued availability and acceptable performance of the service used to generate analysis content.
- **Testing and quality assurance:** Adequate validation of the payment-gating and report-generation experience before release.
- **Client-provided reference material:** Timely provision of any sample report or reference structure needed to finalize what the delivered report should look like.

---

## 14. Risks

| Risk | Business Perspective | Mitigation |
|---|---|---|
| **Timeline risk** | The client's expressed urgency for the fastest possible delivery is more aggressive than a formally confirmed timeline, creating risk of rushed delivery or misaligned expectations. | Establish and confirm a realistic delivery timeline directly with the client rather than relying on informal urgency. |
| **AI quality expectation risk** | The client's reference platform involves human expert review; it is not yet confirmed how closely a fully AI-generated report needs to match that bar, creating risk of expectation mismatch at delivery. | Set clear expectations with the client about what an AI-generated report can and cannot match relative to an expert-reviewed one; gather early feedback to validate quality. |
| **Client feedback / alignment risk** | A specific AI service was discussed with the client by name during scoping; if the approach ultimately used differs from that discussion, the client's expectations may not match what is delivered. | Explicitly reconfirm the chosen approach with the client before final delivery. |
| **Scope creep risk** | Several deferred features (visual previews, a conversational assistant, an internal review capability) were raised directly by the client during scoping and could be informally pulled into the current phase without active management. | Maintain and communicate clear phase boundaries; require a separate scope and budget agreement for any deferred item. |
| **Technology uncertainty risk** | The technical approach chosen internally for a key part of the experience has not yet been validated against the hosting environment the client requires, which could affect delivery timeline if a fallback approach becomes necessary. | Validate feasibility early and flag any needed adjustment to the client promptly rather than late in delivery. |
| **Market adoption risk** | It is not yet known whether real users will find the AI-automated experience compelling enough to pay for, given the client's stated goal of validating demand. | Treat Phase 1 explicitly as a validation exercise; use real usage and conversion data to inform further investment decisions. |
| **Data privacy / regulatory risk** | Collecting facial photos touches personal data and biometric-privacy considerations that vary by user location, and no consent or retention policy has yet been defined. | Define and communicate a data handling and consent approach with the client before broad launch. |
| **Payment risk** | The specific markets and currencies the platform must support are not yet confirmed, which could limit usability for some users at launch. | Confirm target markets and currencies with the client ahead of launch. |

---

## 15. Success Criteria

- A real user can complete the entire journey — questionnaire, photo upload, analysis, payment, and report — without manual intervention.
- Payment is successfully completed and reliably results in the full report being unlocked, every time.
- The report delivered to the user reflects both their photo and their questionnaire answers, covering all confirmed feature areas.
- Users can access a basic dashboard to view and re-download their own previously generated reports.
- The client reviews and formally accepts the delivered platform against the agreed Phase 1 scope.
- The client's own team confirms they can review, run, and continue developing the platform independently after handoff.

---

## 16. Future Business Opportunities

The following were discussed directly with the client during scoping as potential future directions, and are not part of the current confirmed scope:

- A conversational AI assistant allowing users to ask follow-up questions about their own results.
- AI-generated hairstyle recommendation previews.
- AI-generated outfit recommendation previews.
- AI-generated aging simulation previews, showing a user's projected appearance at future points in time.
- An internal review capability allowing the client's team to adjust reports before they reach the user, alongside a fuller internal dashboard.
- Support for an additional payment method.
- Automated email communications tied to key steps in the user journey.
- Marketing and conversion-tracking capabilities.
- Subscription or recurring billing models, as a future monetization path beyond the current one-time payment.

Each of these represents a candidate for a future phase and would require its own scope and budget agreement before development begins.

---

## 17. Business Timeline

| Phase | Description |
|---|---|
| **Phase 1 — Scope & Agreement** | Client and development team align on the confirmed Phase 1 feature set and budget. *(Completed)* |
| **Phase 2 — MVP Development** | The confirmed Phase 1 feature set is built out. *(In Progress)* |
| **Phase 3 — Internal Review** | The completed experience is validated end-to-end before being presented to the client. |
| **Phase 4 — Client Review & Acceptance** | The client reviews the delivered platform against the agreed scope and provides formal acceptance. |
| **Phase 5 — Launch & Handoff** | The platform is made available for real use and handed off to the client's own team. |
| **Phase 6 — Post-Launch Validation** | Real user activity is reviewed to determine whether further investment (Phase 2 opportunities) is warranted. |

*No specific calendar dates have been formally confirmed for these phases; only informal urgency has been expressed by the client.*

---

## 18. Open Business Questions

- What exact facial attributes must the analysis cover, beyond the eleven confirmed feature areas, if any additional depth is expected?
- Does the AI service ultimately used to generate the analysis match what was discussed with the client by name during scoping — and if not, has this been communicated and reconfirmed?
- Is the intended payment model strictly one-time, or should a future subscription option be considered as part of business planning?
- What markets and currencies must be supported for payment at launch?
- What is the client's actual required or desired delivery date, beyond the general preference for speed?
- What data retention and consent approach should apply to uploaded facial photos, given privacy considerations?
- ~~Is a full account system required for users, or is a lighter-weight, session-based way of returning to the dashboard acceptable?~~ **Resolved:** a full account system is required (see §9, §11).
- How closely does the client expect the AI-generated report to match the depth and presentation of the expert-reviewed reference report they shared?

---

## 19. Approval Section

| Role | Name | Signature | Date |
|---|---|---|---|
| **Business Owner** | | | |
| **Client** | Jay Michaels | | |
| **Product Owner** | | | |
| **Project Manager** | | | |

---

*This document reflects the confirmed Phase 1 business scope as understood from the original client requirement, the client discussion and meeting notes, and the requirement engineering analysis. It should be revisited as the Open Business Questions in Section 18 are resolved.*
