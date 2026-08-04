# Product Requirements Document (PRD)
## AI-Powered Facial Analysis Platform — Phase 1 (MVP)

---

## 1. Document Information

| Field | Detail |
|---|---|
| **Document Name** | PRD.md — Product Requirements Document |
| **Version** | 1.0 |
| **Status** | Draft — Pending Client Review |
| **Author** | Product Management Team |
| **Date** | July 27, 2026 |
| **Audience** | Product Team, UX Team, Development Team, QA Team, Client (Jay Michaels) |

---

## 2. Product Overview

### Product Summary
The product is a self-service, AI-powered facial analysis web platform, conceptually similar to Qoves.com. A user completes a personalization questionnaire, uploads a facial photo, and receives an AI-generated facial analysis report covering multiple facial feature areas. The full report is unlocked only after a one-time payment.

### Product Purpose
The platform replaces a traditionally slow, expensive, expert-reviewed facial analysis process with a near-instant, automated, self-service alternative. Its purpose in this phase is to validate — with real users and real payments — whether an AI-generated version of this experience is compelling enough to become a real, sellable product.

### Target Users
- **End users** who want fast, affordable, self-service insight into their facial features and proportions, without booking an expert consultation.
- **The client's internal team**, who will use a basic dashboard to access and download generated reports, and who will continue operating and extending the platform after handoff.

### Product Vision
Beyond this MVP, the product is envisioned to grow into a fuller AI-powered personalization platform — including AI-generated visual previews (hairstyle, outfit, aging), a conversational assistant for follow-up questions, an internal report-review capability, and expanded payment and marketing infrastructure. None of this is part of the current confirmed scope; it represents long-term direction only.

---

## 3. Product Goals

### Short-Term Goals (Phase 1 — Current Scope)
- Let a real user complete the entire journey — questionnaire, photo upload, analysis, payment, and report — with no manual intervention from the business or development team.
- Guarantee the full report is only ever visible after a completed payment.
- Produce a structured report that reflects both the user's photo and their questionnaire answers.
- Deliver a working product the client's team can review, use, and extend on their own.
- Establish a real baseline for completion and payment-conversion behavior to guide further investment.

### Long-Term Goals (Beyond Phase 1)
- Become a credible, self-service alternative to premium, expert-reviewed facial analysis services.
- Expand into a broader personalization platform: AI-generated visual previews, a conversational results assistant, and an internal report-review workflow.
- Broaden payment options, add automated user communications, and add marketing/conversion tracking.
- Grow from a single lean MVP into a platform the client's team can scale and operate independently.

---

## 4. Target Users / User Personas

### Persona 1 — The Curious Self-Improver (Primary User)
| Attribute | Detail |
|---|---|
| **Name** | Maya |
| **Age** | 26 |
| **Goals** | Wants a fast, affordable read on her facial features and proportions without booking an expensive, in-person consultation. |
| **Motivations** | Curiosity about her appearance, interest in self-improvement, enjoys personalized digital experiences. |
| **Pain Points** | Expert-reviewed facial analysis services are slow, costly, and inconvenient to access; she has no affordable self-service alternative today. |
| **Usage Scenario** | Maya discovers the platform online, completes the questionnaire on her phone during a break, uploads a selfie guided by the on-screen checklist, previews a teaser of her results, pays a small one-time fee, and downloads her full report. |

### Persona 2 — The Price-Conscious Explorer (Primary User)
| Attribute | Detail |
|---|---|
| **Name** | Daniel |
| **Age** | 34 |
| **Goals** | Wants to understand his facial proportions and feature areas before deciding whether a paid, expert-level service is worth it. |
| **Motivations** | Time-sensitive and price-sensitive; wants a quick, low-cost way to test the value of this kind of analysis before committing to anything more expensive. |
| **Pain Points** | Feels priced out of premium expert-reviewed services and is unwilling to commit money without first seeing some value. |
| **Usage Scenario** | Daniel completes the questionnaire and upload flow, reviews the preview shown before payment, and only proceeds to pay once he feels the preview demonstrates real value. |

### Persona 3 — The Client Operations Lead (Secondary User)
| Attribute | Detail |
|---|---|
| **Name** | Represents the client's internal team (e.g., a role like Jay's own operations or product staff) |
| **Age** | N/A — internal role |
| **Goals** | Validate real user demand for the product, monitor how users move through the funnel, and access generated reports directly. |
| **Motivations** | Wants a working product the internal team can test with real users and continue building on without depending on the original development team. |
| **Pain Points** | Cannot yet offer this experience at scale without an automated flow; depends on the platform functioning end-to-end without manual steps. |
| **Usage Scenario** | The operations lead uses the basic dashboard to see which reports have been generated and downloaded, using this as an early signal of product-market fit. |

*No other user roles (e.g., clinicians, partner businesses, or administrators with report-editing rights) have been confirmed for this phase.*

---

## 5. User Journey

```
Landing Page
     ↓
Authentication Gate (Sign In / Sign Up)
     ↓
Onboarding Questionnaire (23 questions, branching logic)
     ↓
Photo Upload (guided validation checklist)
     ↓
AI Facial Analysis (processing state)
     ↓
Preview (limited teaser of results)
     ↓
Payment (one-time, gates full report)
     ↓
Unlocked Report (full structured report)
     ↓
Download (branded report)
     ↓
Dashboard (view/re-download past reports, start a new analysis)
```

**Landing Page** — The user arrives and is introduced to the product and its value proposition. Navigation offers How It Works, Sign In, and Sign Up — there is no Pricing page in the MVP.

**Authentication Gate** — An unauthenticated user who clicks "Start My Analysis" is directed to Sign In / Sign Up rather than entering the questionnaire directly. Once authenticated, the user continues into the questionnaire, preserving their original intent. A user who instead clicks "Sign In" or "Sign Up" directly from the landing-page navigation is taken to the Dashboard after authenticating, not automatically into a new analysis.

**Onboarding Questionnaire** — The user answers a guided, branching set of 23 questions. Branching logic tailors later questions based on earlier answers, so the questionnaire feels personalized rather than generic. This step must be completed before analysis can begin. Requires authentication.

**Photo Upload** — The user uploads a facial photo. An on-screen validation checklist (similar in spirit to the client's reference platform) helps the user confirm lighting, angle, and framing are usable before submitting.

**AI Facial Analysis** — The submitted photo and the questionnaire answers are processed together, so the resulting analysis reflects the user's individual context rather than the photo alone. The user sees a clear processing/waiting state during this step.

**Preview** — Before being asked to pay, the user may see a limited preview or teaser of their results, intended to build confidence in the value of the full report.

**Payment** — The user is prompted to complete a one-time payment. The full report remains locked until payment is confirmed successful.

**Unlocked Report** — Once payment is confirmed, the user is shown their full, structured report covering all confirmed facial feature areas.

**Download** — The user can download a branded copy of their unlocked report.

**Dashboard** — The user can return at any time to a basic personal dashboard to view or re-download their own previously generated reports (or see an empty state with a "Start New Analysis" action if they have none), and to start a new analysis at any time via a prominent "Start New Analysis" button.

---

## 6. User Stories

### US-001
**As a** user, **I want** to answer a guided, branching questionnaire, **so that** my analysis feels personalized to me rather than generic.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - The questionnaire presents 23 questions with branching logic that adapts later questions to earlier answers.
  - The user cannot proceed to photo upload until the questionnaire is completed.
  - The user's answers are available as context for the analysis step.

### US-002
**As a** user, **I want** clear guidance while uploading my photo, **so that** I submit an image that produces a usable analysis.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - The user sees an on-screen validation checklist (e.g., lighting, angle, framing) before or during upload.
  - The user is told clearly if their photo does not meet the checklist and can re-upload.
  - The user cannot proceed to analysis without a photo that passes validation.

### US-003
**As a** user, **I want** to see that my analysis is being generated, **so that** I understand the platform is working on my personalized results.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - A visible processing/waiting state is shown while the analysis runs.
  - The user is taken automatically to the preview once analysis completes.
  - If analysis fails, the user receives a clear message and a way to retry.

### US-004
**As a** user, **I want** to see a limited preview of my results before paying, **so that** I can judge whether the full report is worth paying for.
- **Priority:** Should Have
- **Acceptance Criteria:**
  - A teaser view of the report is shown prior to payment.
  - The preview does not expose the full report content.
  - The preview leads clearly into the payment step.

### US-005
**As a** user, **I want** to pay once to unlock my full report, **so that** I only pay for value I can already see a preview of.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - The user can complete a one-time payment through the confirmed payment method.
  - The full report is inaccessible until payment is confirmed successful, with no exceptions.
  - If payment fails, the user is informed and can retry without losing their questionnaire or analysis progress.

### US-006
**As a** user, **I want** to view my full, unlocked report after payment, **so that** I can see all the analysis I paid for.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - The report covers all eleven confirmed facial feature areas.
  - The report content reflects both the user's photo and questionnaire answers.
  - The report is presented in a clear, structured, branded format.

### US-007
**As a** user, **I want** to download my report, **so that** I can keep and share it outside the platform.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - The user can download a branded copy of their unlocked report.
  - The downloaded copy matches the on-screen report content.

### US-008
**As a** user, **I want** to return later and access my past reports, **so that** I don't lose access to something I already paid for.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - The user can access a personal dashboard listing their previously generated reports.
  - The user can re-download any previously purchased report at any time after purchase.
  - Only the user who generated and paid for a report can access it.

### US-009
**As the** client's internal team, **I want** the platform to run the full journey without manual steps, **so that** we can test it with real users without our team intervening.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - A user can complete questionnaire → upload → analysis → payment → report entirely unassisted.
  - No manual action from the business or development team is required for a user to reach their report.

### US-010
**As the** client's internal team, **I want** a codebase and product we can continue running and extending ourselves, **so that** we are not dependent on the original development team after handoff.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - The delivered platform runs on the client's chosen hosting environment.
  - The client's team confirms they can review, run, and continue developing the platform independently.

### US-011
**As a** first-time visitor, **I want** to be prompted to sign in or create an account when I try to start my analysis, **so that** my results are tied to an account I can return to.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - Clicking "Start My Analysis" while signed out shows Sign In and Sign Up options rather than entering the questionnaire.
  - After successful authentication, the user continues directly into the questionnaire (original intent preserved).

### US-012
**As a** returning user, **I want** signing in directly from the landing page to take me to my dashboard, **so that** I can see my existing reports rather than being dropped into a new analysis.
- **Priority:** Must Have
- **Acceptance Criteria:**
  - Signing in or signing up directly from the landing-page navigation (not via "Start My Analysis") redirects to the Dashboard.
  - The Dashboard offers a clear "Start New Analysis" action for the user to begin a first or additional analysis.

---

## 7. Functional Requirements

### Authentication

**Functional Requirements**
- FR-000a: The system shall allow a visitor to browse the public landing page without an account.
- FR-000b: The system shall require an authenticated user before the questionnaire, upload, analysis, checkout, dashboard, report viewing, or report download steps become available.
- FR-000c: An unauthenticated user who selects "Start My Analysis" shall be directed to Sign In / Sign Up, then continued into the questionnaire on success.
- FR-000d: An unauthenticated user who selects "Sign In" or "Sign Up" directly from the landing-page navigation shall be redirected to the Dashboard on success, not into a new analysis.
- FR-000e: The system shall derive the current user's identity from the authenticated session/token on every request; it shall never trust a client-supplied user identifier for ownership.

**Acceptance Criteria**
- A signed-out user cannot reach the questionnaire, upload, analysis, checkout, dashboard, or report pages by direct navigation.
- Post-authentication redirect correctly reflects which entry point (Start My Analysis vs. direct Sign In/Sign Up) the user came from.
- No endpoint accepts or trusts a `user_id` supplied by the client for ownership purposes.

### Questionnaire

**Functional Requirements**
- FR-001: The system shall present a 23-question onboarding questionnaire.
- FR-002: The system shall apply branching logic so that a user's answers influence which subsequent questions they are shown.
- FR-003: The system shall require the questionnaire to be completed before the photo upload step becomes available.
- FR-004: The system shall retain the user's questionnaire answers for use as context in the analysis step.

**Acceptance Criteria**
- A user cannot skip ahead to upload without finishing the questionnaire.
- At least one branching path can be demonstrated where an earlier answer changes a later question.
- Completed questionnaire answers are retrievable during analysis.

### Upload

**Functional Requirements**
- FR-005: The system shall allow a user to upload a single facial photo.
- FR-006: The system shall present an on-screen validation checklist to guide the user toward a usable photo (e.g., lighting, angle, framing).
- FR-007: The system shall reject photos that fail validation and clearly explain why, allowing the user to re-upload.
- FR-008: The system shall require a validated photo before the analysis step can begin.

**Acceptance Criteria**
- A user attempting to upload an unusable photo (e.g., poor framing) receives specific, actionable feedback.
- A user cannot proceed to analysis without a photo that has passed validation.

### Analysis

**Functional Requirements**
- FR-009: The system shall generate a facial analysis using both the user's uploaded photo and their questionnaire answers as input.
- FR-010: The system shall display a clear processing/waiting state to the user while analysis is running.
- FR-011: The system shall notify the user and offer a retry path if analysis fails to complete.

**Acceptance Criteria**
- Two users with the same photo but different questionnaire answers receive analyses that reflect their individual answers.
- The user is never left on a blank or unresponsive screen during analysis; a status indicator is always visible.
- A failed analysis attempt results in a clear, user-facing message rather than a silent failure.

### Preview

**Functional Requirements**
- FR-012: The system shall show the user a limited preview of their results before requesting payment.
- FR-013: The preview shall not expose the full content of the gated report.
- FR-014: The preview shall present a clear call to action leading into payment.

**Acceptance Criteria**
- The preview is visibly distinct from — and less complete than — the full unlocked report.
- A user viewing the preview cannot access full report content without completing payment.

### Payment

**Functional Requirements**
- FR-015: The system shall require a completed, successful one-time payment before the full report is unlocked.
- FR-016: The system shall gate the full report reliably — 100% of the time — behind payment confirmation, not merely a client-side redirect.
- FR-017: The system shall inform the user clearly if payment fails and allow the user to retry without losing their questionnaire, photo, or analysis progress.

**Acceptance Criteria**
- A user cannot access the full report by any path (e.g., navigating directly to the results page) without a confirmed successful payment.
- A failed payment attempt does not require the user to redo the questionnaire, upload, or analysis steps.
- A successful payment reliably and consistently unlocks the corresponding report.

### Report

**Functional Requirements**
- FR-018: The system shall generate a structured report covering all eleven confirmed facial feature areas: Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, and Ears.
- FR-019: The system shall present the report in a clear, branded format.
- FR-020: The system shall allow the user to download a branded copy of their unlocked report.

**Acceptance Criteria**
- Every generated report includes content addressing all eleven confirmed feature areas.
- The downloadable copy of the report matches what the user sees on-screen and carries the platform's branding.

### Dashboard

**Functional Requirements**
- FR-021: The system shall provide a basic personal dashboard where a user can view their previously generated reports.
- FR-022: The system shall allow a user to re-download any previously purchased report at any time after purchase.
- FR-023: The system shall ensure only the user who generated and paid for a report can access it through the dashboard.
- FR-024: The system shall always show a prominent "Start New Analysis" action on the dashboard, regardless of whether the user has existing reports.
- FR-025: The system shall show a clear empty state (e.g., "No reports available yet.") with a "Start New Analysis" action when the user has no reports.

**Acceptance Criteria**
- A returning user can locate and re-download a report they previously purchased.
- A user cannot view or download a report belonging to a different user.
- A first-time authenticated user with zero reports sees an empty state, not an error, and a clear path to start their first analysis.

---

## 8. Non-Functional Requirements

| Category | Requirement |
|---|---|
| **Usability** | The questionnaire, upload, and payment flow must be simple enough for a first-time user to complete without assistance or instructions. |
| **Reliability** | Report access must reliably and consistently reflect successful payment, with no cases of a paying user being locked out or a non-paying user gaining access. |
| **Availability** | The platform must be available for real users to complete the full journey during normal usage, without requiring manual intervention from the business or development team. |
| **Performance (business level)** | Users must receive clear feedback that their analysis is in progress and must not be left waiting without any indication of status. |
| **Accessibility** | Core flows (questionnaire, upload, payment, report viewing) should be usable by users with typical assistive needs (e.g., readable text, clear form labeling), consistent with an MVP-stage product. |
| **Security (business perspective)** | Only the user who owns a report may access it; payment confirmation must be the sole trigger for unlocking a report. |
| **Scalability** | The platform must support real users completing the journey concurrently as usage grows beyond initial testing, without requiring manual handling per user. |
| **Maintainability** | The delivered product must be understandable and extendable by the client's own team without needing the original development team. |
| **Privacy** | Facial photos are personal, and in some cases biometric, data; the product must handle this data in a way that respects user privacy, pending a finalized retention and consent policy. |

---

## 9. Product Features (MoSCoW Prioritization)

### Must Have (Phase 1)
- Guided onboarding questionnaire (23 questions, branching logic)
- Photo upload with on-screen validation checklist
- AI facial analysis personalized using questionnaire context
- Structured report covering all eleven confirmed facial feature areas
- One-time payment gating the full report
- Downloadable, branded report
- Basic user dashboard to view/re-download past reports
- Delivery in a form the client's own team can continue developing

### Should Have (Phase 1)
- A limited preview/teaser of the report shown before payment, to support conversion

### Could Have (Future Consideration)
- Support for multiple photo angles in a single analysis
- Social sharing of results

### Won't Have (Phase 1 — Deferred to Phase 2 or Later)
- AI-generated hairstyle recommendation previews
- AI-generated outfit recommendation previews
- AI-generated aging simulation previews
- A conversational AI assistant for user Q&A about their own results
- An internal admin/review capability for adjusting reports before delivery
- A full internal dashboard exposing complete underlying data across all users
- A second payment method (e.g., PayPal)
- Automated email communications (confirmations, report-delivery notices)
- Marketing/conversion tracking (e.g., pixel-based analytics)
- Subscription or recurring billing models
- Multi-language support and native mobile applications

---

## 10. Business Rules

- One completed payment unlocks exactly one report.
- Only the user who generated and paid for a report may access that report.
- The onboarding questionnaire must be fully completed before analysis can begin.
- A validated photo is required before analysis can begin.
- The full report remains accessible to its owner at any time after purchase.
- A preview may be shown before payment, but it must never expose full report content.
- No report may be unlocked without a confirmed successful payment — a pending or failed payment must never unlock a report.
- The complete user journey — from questionnaire through report delivery — must function without manual intervention from the business or development team.

---

## 11. Product Constraints

- **Budget:** Phase 1 is bounded by a fixed price agreed directly with the client, which limits the feature set to what is defined in this document.
- **Timeline:** The client has repeatedly expressed a preference for the fastest possible delivery; no formally confirmed delivery date exists for the current agreed scope.
- **MVP scope:** This phase is deliberately narrow, focused on proving the "questionnaire → analysis → payment → report" loop rather than delivering a fully-featured platform.
- **Client-directed hosting:** The platform must be delivered on a platform the client's own team can directly continue developing on, per explicit client request.
- **External dependencies:** Core functionality depends on third-party services outside the project's control, including a payment provider and an AI analysis capability.

---

## 12. Assumptions

- No formally confirmed delivery date exists for the current agreed scope; only informal urgency has been expressed by the client.
- The report is assumed to be fully AI-generated with no human review or editing step in this phase, since no such step was confirmed (an admin/review capability is explicitly deferred).
- The user dashboard is assumed to be limited to a user viewing and downloading their own past reports, not a full internal view of all underlying data across users.
- ✅ **Confirmed (supersedes the prior open assumption):** A full account system (sign up/sign in), not a lightweight session-only mechanism, is required to support per-user report ownership and dashboard access, and gates the entire analysis workflow.
- The specific AI analysis approach discussed with the client by name during scoping should be explicitly reconfirmed before final delivery, so expectations about analysis quality and behavior remain aligned with what was discussed.
- No specific conversion rate, revenue target, or pricing model beyond "one-time payment" has been confirmed; success in this phase will be evaluated primarily on functional completion and real-user validation.
- The specific markets and currencies the platform needs to support for payment have not been confirmed.

---

## 13. Dependencies

- **Client approval:** Timely client review and sign-off on scope, reference materials, and expected report structure.
- **End users:** Real users willing to complete the questionnaire, upload a photo, and pay to unlock a report.
- **AI analysis capability:** Continued availability and acceptable quality/performance of the service used to generate the facial analysis content.
- **Payment provider:** Continued availability and correct functioning of the confirmed payment provider.
- **Client-provided reference material:** Timely provision of any sample report or reference structure needed to finalize what the delivered report should look like.
- **Business approvals:** Client sign-off at key milestones, including final acceptance of the delivered Phase 1 scope.

---

## 14. Error Scenarios

| Scenario | Expected Product Behavior |
|---|---|
| **Invalid photo** | The user is shown clear, specific feedback on why their photo failed the validation checklist (e.g., poor lighting or framing) and is prompted to re-upload. The user is not allowed to proceed to analysis with an invalid photo. |
| **Payment failed** | The user is informed their payment did not succeed and is given the option to retry. Their questionnaire, photo, and analysis progress are preserved so they do not need to restart the journey. The report remains locked. |
| **Analysis failed** | The user is shown a clear message that their analysis could not be completed and is offered a way to retry, rather than being left on an indefinite loading state. |
| **Network issue** | The user's progress (questionnaire answers, uploaded photo, analysis state) is preserved where possible, so a temporary disruption does not force the user to restart from the beginning. |
| **User leaves checkout** | If a user abandons the payment step, their questionnaire, photo, and analysis remain associated with their session so they can return and complete payment later without repeating earlier steps. |
| **Report unavailable** | If a user who has already paid cannot access their report, this is treated as a critical failure requiring prompt resolution, since payment must reliably result in report access. |

---

## 15. Success Metrics (KPIs)

| Metric | Target |
|---|---|
| Questionnaire Completion Rate | TBD |
| Upload Success Rate (photos passing validation) | TBD |
| Analysis Completion Rate | TBD |
| Payment Conversion Rate | TBD |
| Report Download Rate | TBD |
| Client Acceptance of Phase 1 Scope | Formal client sign-off |

*No specific numeric targets have been confirmed by the client for this phase. Success in Phase 1 will be evaluated primarily on functional completion of the end-to-end journey and on real-user behavior data, which will inform whether specific numeric targets are set for future phases.*

---

## 16. MVP Scope

### Phase 1 (Current, Confirmed Scope)
- User authentication (sign up, sign in, sign out), required before the analysis workflow
- Onboarding questionnaire (23 questions, branching logic)
- Photo upload with validation checklist
- AI facial analysis using questionnaire context
- Preview/teaser shown before payment
- One-time payment gating the full report
- Structured report covering all eleven confirmed feature areas
- Downloadable, branded report
- Basic user dashboard
- Delivery the client's team can continue developing independently

### Phase 2 (Discussed, Not Yet Scoped or Budgeted)
- AI-generated hairstyle recommendation previews
- AI-generated outfit recommendation previews
- AI-generated aging simulation previews
- A conversational AI assistant for user Q&A about their own results
- An internal admin/review capability for adjusting reports before delivery
- A second payment method
- Automated email communications
- Marketing/conversion tracking

### Future Vision (Long-Term Direction, Not Yet Discussed for Scoping)
- Subscription or recurring billing models
- An expanded internal dashboard with fuller underlying data access
- Multi-language support and native mobile applications

---

## 17. Future Enhancements

The following were explicitly discussed with the client as future-phase candidates and are not part of the current confirmed scope:

- AI-generated hairstyle recommendation previews
- AI-generated outfit recommendation previews
- AI-generated aging simulation previews (now / 10 years / 20 years)
- A conversational AI assistant (ChatGPT-based) for users to ask questions about their own results
- An internal admin/review capability allowing the client's team to adjust reports before delivery
- An additional payment method
- Automated email notifications tied to key steps in the journey
- Marketing and conversion-tracking capabilities
- Subscription or recurring billing models

---

## 18. Open Product Questions

- What exact facial attributes or depth of detail must the analysis cover within each of the eleven confirmed feature areas?
- Has the AI analysis approach ultimately used been explicitly reconfirmed with the client, since a specific AI service was discussed with them by name during scoping?
- Is the payment model strictly one-time for Phase 1, or should planning account for a future subscription option?
- What markets and currencies must be supported for payment at launch?
- What is the client's actual required or desired delivery date, beyond a general preference for speed?
- What data retention and consent approach should apply to uploaded facial photos, given privacy considerations?
- ~~Is a full account system required for users, or is a lighter-weight, session-based way of returning to the dashboard acceptable?~~ **Resolved:** a full account system is required (see §7 Authentication, §12).
- How closely does the client expect the AI-generated report to match the depth and presentation of the expert-reviewed reference report they shared during scoping?
- What specific criteria will the client use to judge the handed-off product as "clean and understandable enough" to continue developing independently?

---

## 19. Product Acceptance Criteria

The product will be considered complete from a product perspective when:

- A real user can create an account or sign in, then complete the entire journey — questionnaire, photo upload, analysis, preview, payment, and report — without manual intervention from the business or development team.
- An unauthenticated visitor cannot reach the questionnaire, upload, analysis, payment, dashboard, or report pages by any path.
- Payment is completed successfully and reliably results in the full report being unlocked, every time, with no exceptions.
- The delivered report reflects both the user's photo and their questionnaire answers, and covers all eleven confirmed facial feature areas.
- The user can download a branded copy of their report.
- The user can access a basic dashboard to view and re-download their own previously generated reports.
- The client formally reviews and accepts the delivered platform against the agreed Phase 1 scope.
- The client's own team confirms they can review, run, and continue developing the platform independently after handoff.

---

## 20. Glossary

| Term | Definition |
|---|---|
| **Analysis** | The AI-generated facial assessment produced from a user's uploaded photo combined with their questionnaire answers. |
| **Preview** | A limited, teaser view of a user's results shown before payment, intended to demonstrate value without revealing the full report. |
| **Unlocked Report** | The complete, structured facial analysis report made visible to a user immediately after a successful payment. |
| **Dashboard** | The basic, user-facing area where a user can view and re-download their own previously generated reports. |
| **Questionnaire** | The guided, 23-question onboarding flow with branching logic used to personalize the analysis. |
| **Feature Area** | One of the eleven confirmed facial regions covered by the report: Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears. |
| **Phase 1 / MVP** | The current, confirmed scope of the product: the core questionnaire → upload → analysis → payment → report loop. |
| **Phase 2** | Discussed but not-yet-scoped features (visual AI previews, chat assistant, admin panel, additional payment method, email, tracking). |
| **Gating** | The mechanism by which the full report remains inaccessible until a payment is confirmed successful. |
| **Branded Report** | The downloadable, styled version of a user's unlocked report, carrying the platform's visual identity. |

---

## 21. Approval

| Role | Name | Signature | Date |
|---|---|---|---|
| **Product Owner** | | | |
| **Client** | Jay Michaels | | |
| **Business Owner** | | | |
| **Project Manager** | | | |

---

*This PRD reflects the confirmed Phase 1 product scope as understood from the original client requirement, the client discussion and meeting notes, the Business Requirements Document, and the requirement engineering analysis. It should be revisited as the Open Product Questions in Section 18 are resolved, and does not describe implementation, architecture, or technology decisions, which are defined in separate engineering documents.*
