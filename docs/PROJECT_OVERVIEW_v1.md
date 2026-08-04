# 1. Project Overview

The product is an **AI-powered facial analysis platform**, conceptually similar to Qoves.com, that allows a user to complete a personalization questionnaire, upload a facial photo, and receive an AI-generated facial analysis report covering multiple facial feature areas. Access to the full report is gated behind a one-time payment.

The business problem it solves is the cost, turnaround time, and inaccessibility of traditional facial analysis services, which typically rely on manual or expert-reviewed reporting (as referenced by the client's Qoves example). By automating this through AI and computer vision, the platform aims to deliver a comparable, structured output faster and at lower cost.

The MVP is being built to validate whether this AI-automated approach can produce a report and user experience compelling enough to support a real product, before further investment is made in more advanced capabilities.

This document reflects the **latest confirmed product direction from the client discussion**, combined with the **confirmed internal technical direction** for implementation, and supersedes the original Upwork job post and any earlier vendor estimates where they conflict.

---

# 2. Business Objective

The client's goal is to validate a facial-analysis product concept with real users as quickly as possible. The MVP exists to prove out the core "onboarding → analysis → payment → report" loop as a functioning, sellable experience, rather than to deliver a fully-featured platform on the first release.

The expected business outcome is a working product the client's own team can test with users, iterate on, and extend independently — without dependency on the original development team for future changes.

---

# 3. Project Vision

Beyond the MVP, the client has expressed interest in a more complete facial-analysis platform that includes:

- AI-generated visual previews (hairstyle, outfit, and aging simulations)
- A conversational AI assistant so users can ask follow-up questions about their own results
- An internal review/admin capability so the client's team can adjust reports before they reach the user
- Broader payment and marketing infrastructure (an additional payment provider, automated email communications, ad-pixel/analytics tracking)

These items were raised directly by the client during scoping discussions and represent the long-term direction, not confirmed near-term work. No product direction beyond what the client described is assumed.

---

# 4. Target Users

**Primary users:** End users / consumers seeking a fast, affordable, self-service facial analysis (features, proportions, skin) via photo upload, without needing an in-person or expert-reviewed consultation.

**Secondary users:** The client's internal team, who will use a basic dashboard to access and download generated reports, and who are expected to continue building on the platform themselves after handoff.

*No other user roles (e.g., clinicians, partner businesses, administrators with report-editing rights) were confirmed in any source.*

---

# 5. Problem Statement

**Existing problem:** Services offering detailed facial analysis (the client's cited reference point, Qoves) typically involve a human expert reviewing and preparing the final report. This makes the process slower and more expensive to deliver at scale.

**Current limitations:** A manually-reviewed process is difficult to offer instantly or affordably to a large number of users, limiting how quickly the client can validate demand for this type of product.

**How this platform improves the experience:** By using computer vision and AI to generate the facial analysis and report directly from a user's photo and questionnaire responses, the platform removes the manual review bottleneck, enabling a near-instant, self-service experience that a small team can operate and improve iteratively based on real user behavior.

---

# 6. Core Features

The following are the confirmed high-level features for the current phase:

1. **User authentication (sign up / sign in / sign out)**, required before a user may begin the analysis workflow. Confirmed as a Phase 1 requirement — see §7 and §14.
2. **Onboarding questionnaire** with branching logic, used to personalize the analysis.
3. **Photo upload with guided validation**, so users submit a usable image (correct lighting, angle, etc.).
4. **AI facial analysis**, using the questionnaire responses as additional context so results are personalized rather than photo-only.
5. **Structured facial analysis report**, covering multiple confirmed feature areas of the face.
6. **Downloadable, branded report output.**
7. **Payment integration**, with the full report gated until payment is completed.
8. **Basic authenticated user dashboard**, showing only the current user's own generated reports, with a prominent "Start New Analysis" entry point.
9. **Deployment on a platform the client's team can continue developing on directly**, with a clean, understandable codebase.

---

# 7. High-Level User Journey

**Landing Page** — User arrives at the platform and is introduced to the product. The public landing page (nav: How It Works, Sign In, Sign Up — no Pricing page in the MVP) is accessible without authentication; the analysis workflow is not.

↓

**Authentication Gate** — An unauthenticated user who clicks "Start My Analysis" is directed to Sign In / Sign Up before entering the questionnaire. A user who clicks "Sign In" or "Sign Up" directly from the landing-page navigation is instead taken to the Dashboard after authenticating, not directly into the questionnaire. Original navigation intent is preserved across authentication (see `ARCHITECTURE.md` for the redirect-intent strategy).

↓

**Onboarding Questionnaire** — User answers a series of branching questions to personalize their analysis. Requires authentication.

↓

**Photo Upload** — User uploads a facial photo, guided by an on-screen validation checklist to ensure the image is usable.

↓

**AI Facial Analysis** — The questionnaire responses and photo are processed to generate a personalized facial analysis.

↓

**Payment** — User is prompted to pay to unlock the full report; a preview/teaser may be shown beforehand.

↓

**Report Generation** — A structured, branded report is produced from the analysis.

↓

**Results** — Upon successful payment, the user is shown their full report and can download it.

↓

**Dashboard / Post-analysis Experience** — Every authenticated user has access to a basic dashboard, showing only their own previously generated reports (or an empty state if none exist) and a prominent "Start New Analysis" action.

---

# 8. High-Level Technology Overview

The following reflects the **confirmed internal technical direction**, which takes precedence over earlier, more general technology discussions from the original proposal stage.

| Area | Confirmed Technology | Why It Fits |
|---|---|---|
| **Frontend** | Next.js | A widely-supported, well-documented framework, suitable for a small team to maintain and extend without specialized onboarding. |
| **Backend** | FastAPI (Python) | A lightweight, developer-friendly Python framework well-suited to a fast-moving MVP with a small codebase. |
| **Database** | PostgreSQL | A mature, reliable relational database suitable for storing user sessions, questionnaire responses, and report/payment records. |
| **Computer Vision** | MediaPipe + OpenCV | Provides precise facial landmark detection and measurement, consistent with the approach discussed with the client as the foundation for accurate facial analysis. |
| **AI Layer** | Open-source LLM (self-hosted/local deployment) | Used to generate the human-readable interpretation and report content from the computer-vision output and questionnaire context, avoiding reliance on a third-party hosted AI API. |
| **Payments** | Stripe | Confirmed by the client to gate the results page behind successful payment. |
| **Hosting** | Replit | Explicit client requirement, so the client's own team can continue developing the app directly without depending on the original development team. |

**⚠️ Flag for client re-confirmation:** During scoping, the client specifically asked about and the team's final agreed scope description referenced **OpenAI Vision** (a third-party hosted AI service) as the analysis/interpretation layer — not a self-hosted open-source model. The internal technical direction above intentionally moves to a self-hosted open-source LLM instead. Because the client engaged with "OpenAI Vision" by name during scoping, this substitution should be explicitly communicated to and reconfirmed with the client before implementation, so expectations about analysis quality and behavior remain aligned with what was discussed.

This section intentionally stops at technology *direction*; system design, APIs, and database schema belong in `ARCHITECTURE.md` and `DATABASE.md`.

---

# 9. Deliverables

For the current agreed phase, the following business deliverables are expected:

- A working onboarding questionnaire flow with branching logic
- A photo upload flow with guided validation
- A facial analysis pipeline that incorporates questionnaire context
- A structured, branded report covering the confirmed facial feature areas
- A payment-gated results experience
- A basic user dashboard for viewing/downloading past reports
- A clean, understandable codebase deployed on the client's chosen hosting platform, ready for their team to continue building on

---

# 10. Project Scope

### In Scope

- Everything listed under **Core Features** and **Deliverables** above.
- A deliberately lean feature set, prioritized to validate the core "onboarding → analysis → payment → report" loop as a real, usable product.

### Out of Scope

The following were discussed with the client but explicitly deferred to a future phase:

- AI-generated hairstyle and outfit preview images
- AI-generated aging simulation
- A conversational AI assistant for user Q&A about their own results
- An internal admin/review capability for adjusting reports before delivery
- An additional payment provider (beyond the confirmed one)
- Automated email communications (e.g., confirmations, report delivery)
- Analytics/conversion tracking
- A full internal dashboard exposing complete underlying data (only a basic, user-facing report dashboard is in scope now)

---

# 11. Success Criteria

The current phase will be considered successful if:

- A real user can complete the full flow — questionnaire → photo upload → payment → report — without manual intervention.
- The platform produces a structured, branded report covering the confirmed facial feature areas, personalized using questionnaire context.
- Report access is reliably gated behind a completed payment.
- The result is deployed in a state the client's team can review, run, and continue developing independently.
- The codebase is clean and understandable enough for the client's team to extend without needing the original developers.

---

# 12. Constraints

- **Deployment platform:** The application must run on a platform the client's own team can directly continue developing on, per explicit client request (Replit).
- **Timeline:** The client has repeatedly expressed a strong preference for the fastest possible delivery; however, no specific delivery date has been formally reconfirmed for the current agreed scope. This should be clarified before implementation planning proceeds (see Assumptions).
- **Client-maintainable codebase:** The client's team intends to continue development themselves post-handoff, so code clarity and structure are treated as a first-class requirement, not a nice-to-have.
- **Open-source technology preference:** The internal technical direction favors open-source components (e.g., the self-hosted AI layer) where feasible, reducing dependency on paid third-party services.
- **Third-party dependencies:** Core functionality still depends on an external payment provider (Stripe), and the AI layer depends on the availability and performance of a self-hosted model running within the hosting environment.

---

# 13. Risks

**Business Risks**
- The client's reference example (Qoves) involves human expert review; it is not yet confirmed how closely a fully AI-generated report needs to match that bar, creating a risk of expectation mismatch at delivery.
- The client's expressed urgency for the fastest possible delivery is more aggressive than a typical timeline for this scope, creating risk of rushed delivery or misaligned expectations if not addressed directly.

**Product Risks**
- The client has already raised several deferred-phase features (image generation, chat assistant, admin panel) during scoping discussions; without clear phase boundaries being actively maintained, there is a risk these get pulled into the current phase informally.

**Technical Risks**
- The internal decision to use a self-hosted open-source LLM (rather than the previously discussed OpenAI Vision) has not yet been reconfirmed with the client and may need alignment before implementation.
- Running a self-hosted AI model within the Replit hosting environment may face resource or performance limitations compared to a third-party hosted AI service; this should be validated early.

**AI Risks**
- Output quality and consistency of the AI-generated analysis have not been validated against the client's quality bar; without a human review step in the current phase, any inconsistency reaches the user directly.
- A self-hosted open-source model may behave differently in output quality, structure, or consistency compared to the previously discussed hosted AI service, and this difference has not yet been evaluated.

**Integration Risks**
- Report access must be reliably synchronized with successful payment; this is a critical, user-facing integration point that requires careful handling for a good experience.
- The computer vision layer (MediaPipe + OpenCV) and the AI interpretation layer must produce consistent, compatible output for the structured report to be reliable end-to-end.

*Deeper technical risk detail and mitigation strategies belong in `ARCHITECTURE.md`.*

---

# 14. Assumptions

*(Only items not explicitly confirmed by the client are listed here.)*

- No confirmed delivery date exists for the current agreed scope — only informal urgency has been expressed.
- The report is assumed to be fully AI-generated with no human review/editing step in the current phase, since no such step was confirmed (an admin/review capability is explicitly deferred).
- The "basic user dashboard" is assumed to be limited to a user viewing/downloading their own past reports, not a full internal data dashboard (a more complete internal dashboard was raised by the client but not confirmed for the current phase).
- ✅ **Confirmed (supersedes the prior open assumption):** A full account system is required. Authentication (sign up / sign in) gates the entire analysis workflow — questionnaire, upload, analysis, payment, report access, and report download all require a signed-in user. Guest/anonymous access is limited to the public landing page. The specific authentication mechanism is defined in `ARCHITECTURE.md` §9.
- It is assumed the client has not yet been informed of the internal decision to move from OpenAI Vision to a self-hosted open-source LLM; this is treated as an open communication item, not a settled fact.

---

# 15. Future Enhancements

The following were explicitly discussed with the client as future-phase candidates:

- AI-generated hairstyle and outfit preview images
- AI-generated aging simulation
- A conversational AI assistant for user Q&A about their own results
- An internal admin/review capability for adjusting reports before delivery
- An additional payment provider
- Automated email communications
- Analytics/conversion tracking
- An expanded internal dashboard with fuller underlying data access

---

# 16. Conclusion

This project is a lean, validation-focused MVP for an AI facial analysis platform: a user completes a personalized questionnaire, uploads a photo, pays to unlock their results, and receives a structured, AI-generated report, built on a confirmed technology direction (Next.js, FastAPI, PostgreSQL, MediaPipe + OpenCV, a self-hosted open-source AI layer, Stripe, and Replit) that the client's own team can continue building on directly. The scope has been deliberately narrowed from a broader original proposal to focus on proving the core product loop first, with several notable capabilities (visual AI generation, a chat assistant, admin tooling, an additional payment provider, email, and analytics) explicitly deferred to a later phase. One open item — reconfirming the AI layer choice with the client, since a different AI service was discussed with them by name during scoping — should be resolved before implementation begins.
