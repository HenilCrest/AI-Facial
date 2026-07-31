# Manual QA Checklist (TASK-12.8)

**Purpose:** The structured, human-executed walkthrough that is the **final gate before Phase 13 (Deployment)**.
**Scope:** The whole user journey (`PROJECT_OVERVIEW.md` §7) on the deployed staging environment, plus every documented failure and edge case.
**Status:** ⬜ Not yet executed against staging — see [§6 Sign-off](#6-sign-off).

---

## 0. How to use this document

Automated tests cover the logic; this pass covers what a person sees. Both are required — `TESTING_PLAN.md` §1.4 puts manual/UAT as "the thinnest, most expensive layer, reserved for judgment calls", not a re-run of the unit suite by hand.

Run the automated gates **first**. If they fail, stop — there is no value in manually re-discovering a known break.

```bash
make test-coverage
```

Then the payment-specific pass, which has its own runbook: [`backend/tests/payment/test_stripe_test_mode_scenarios.md`](../../backend/tests/payment/test_stripe_test_mode_scenarios.md).

**Recording rule:** every box is ✅ pass, ❌ fail (link the issue), or ⬜ not run. Do not tick a box you did not personally observe. A partially-executed checklist that *looks* complete is worse than an honestly incomplete one.

---

## 1. Environment preflight

Before anything else — this project has lost days twice to a stale process serving the traffic (`CLAUDE.md` §19, ninth post-Phase-10 finding: eight orphaned uvicorn processes across ports 8000/8001/8012).

- [ ] Only the intended backend process is listening — `netstat -ano | grep LISTENING` across the app's port range
- [ ] The frontend's `NEXT_PUBLIC_API_BASE_URL` points at **that** backend
- [ ] The Stripe webhook tunnel forwards to **that** backend — `curl -s http://localhost:4040/api/tunnels`
- [ ] Backend boot log reports the expected model and webhook-secret tail
- [ ] `GET /health` returns healthy, including its database check
- [ ] The CV model asset is present (`python -m scripts.download_cv_models` has been run)
- [ ] Free RAM recorded before starting: **______ GB** — `CLAUDE.md` §19 identifies memory pressure, not model choice, as the dominant latency factor on this hardware

---

## 2. Happy path — the full journey

`PROJECT_OVERVIEW.md` §7. Complete this **as a real user would**, in one sitting, without developer shortcuts.

### 2.1 Questionnaire
- [ ] Landing page renders; the primary CTA reaches the questionnaire
- [ ] Questions appear one at a time with visible progress
- [ ] Back navigation preserves previously entered answers
- [ ] Branching works: answers that should skip a question do skip it
- [ ] Concern-detail questions show options **for the area actually selected**
- [ ] The `{area}` placeholder is substituted with a real area name, never shown literally
- [ ] Submitting an incomplete questionnaire is blocked, naming the missing question
- [ ] Completing it advances to upload

### 2.2 Photo upload
- [ ] The upload control accepts a file by both click and drag-and-drop
- [ ] Guidance/checklist for a usable photo is visible before uploading
- [ ] A valid JPEG/PNG/WebP portrait is accepted
- [ ] Progress is shown during upload; success is unambiguous
- [ ] Advancing to analysis is possible only after a `valid` photo

### 2.3 Analysis
- [ ] Creating the analysis returns immediately — no long blocking spinner before payment
- [ ] The pre-payment view shows a teaser/preview only, **never** full content
- [ ] No feature-area detail is visible anywhere pre-payment (check the page source too, not just the rendered view)

### 2.4 Payment
- [ ] The price shown matches `report_unlock_amount_cents` — ⚠️ still a placeholder, Open Item #11
- [ ] Checkout redirects to Stripe's hosted page
- [ ] Paying with `4242 4242 4242 4242` succeeds and redirects back
- [ ] The app shows a clear "payment received / generating" state, not a dead end

### 2.5 Report
- [ ] Generation completes; time recorded: **______ s** (target 30–60s, `CLAUDE.md` §19)
- [ ] All **11** feature areas render, each with real content
- [ ] The uploaded photo appears in the report header
- [ ] Each feature area shows **its own** region crop (eyes section shows eyes, etc.)
- [ ] Content reads as personalized, not boilerplate
- [ ] No placeholder, `undefined`, `null`, or `{area}` text anywhere

### 2.6 PDF
- [ ] The download button produces a real PDF
- [ ] The cover page shows the enlarged MyFace logo + wordmark
- [ ] The running header shows logo + wordmark + short title — and **no Report ID** on any page (`REPORT_DESIGN_SPEC.md` v1.2)
- [ ] All 11 feature-area pages are present, each with its region crop
- [ ] The PDF opens cleanly in a browser viewer **and** a desktop reader
- [ ] Re-downloading returns the same report without re-running CV/LLM

### 2.7 Dashboard
- [ ] The report appears in the list with correct status and date
- [ ] "View report" opens the full unlocked report
- [ ] Pagination works when more reports exist than one page
- [ ] A brand-new user sees the empty state with a working CTA

---

## 3. `ARCHITECTURE.md` §10 — error-handling table

**Every row of that table has a checklist item here.** This section is the acceptance criterion for TASK-12.8.

### 3.1 Invalid image — *"rejected at the Upload Module before reaching computer vision; specific client-facing feedback"*
- [ ] A `.pdf` renamed to `.png` is rejected with a clear message
- [ ] A file over the size limit is rejected, naming the limit
- [ ] An unsupported type (GIF/SVG/BMP) is rejected
- [ ] A 0-byte file is rejected
- [ ] An image below the minimum dimensions is rejected with a specific reason
- [ ] Every rejection message is human-readable — no status codes or stack traces leaked to the user
- [ ] After a rejection the user can immediately retry, with no page reload

### 3.2 Corrupted image — *"treated as a validation failure at the CV boundary; user is prompted to re-upload"*
- [ ] A truncated/corrupted JPEG surfaces a re-upload prompt, not a generic error
- [ ] The user is not charged and not left in a dead-end state

### 3.3 AI failure, CV stage — *"deterministic failure; surfaced immediately with clear guidance"*
- [ ] A photo with **no face** (landscape/object) fails with actionable guidance
- [ ] A photo with **multiple faces** is rejected, explaining one clear portrait is required
- [ ] A very dark / very blurry photo behaves sensibly (either rejected or analysed — record which)
- [ ] The failure appears **immediately** — no long retry/backoff wait
- [ ] Guidance tells the user what to change, not just that it failed

### 3.4 AI failure, LLM stage — *"retry once with backoff; on repeated failure, surface 'analysis failed, please retry'; do not proceed to payment until a valid structured analysis exists"*
> Induce by stopping the Ollama runtime after payment, then triggering generation.
- [ ] The user sees an explicit "analysis failed, please retry" state — never an infinite spinner
- [ ] The report is **not** shown as complete-but-empty
- [ ] The user is **not** charged a second time to retry
- [ ] Restarting the runtime and retrying produces a full report
- [ ] Backend logs record the retry and the terminal failure (`CLAUDE.md` §15: an unlogged failure is indistinguishable from one that didn't happen)

### 3.5 Payment failure — *"Stripe handles its own failure UI; the backend never unlocks without a verified webhook; abandoned checkouts leave a re-attemptable 'pending payment' state"*
> Full detail in [`test_stripe_test_mode_scenarios.md`](../../backend/tests/payment/test_stripe_test_mode_scenarios.md); these are the user-visible checks.
- [ ] A declined card (`4000 0000 0000 0002`) shows Stripe's own decline UI
- [ ] The report stays locked after a decline
- [ ] Abandoning checkout returns the user to a re-attemptable state
- [ ] A second checkout attempt succeeds normally
- [ ] Refreshing the success page does not double-charge

### 3.6 Database failure — *"fail gracefully with a retryable error; no partial/inconsistent state visible"*
> Induce by stopping PostgreSQL briefly mid-session.
- [ ] A friendly error appears — no raw driver message, no connection string
- [ ] No report appears unlocked without a confirmed payment
- [ ] Recovery after the database returns needs no manual data repair

### 3.7 Network failure (client ↔ backend) — *"client-side retry with visible messaging during upload, analysis polling, and checkout"*
> Induce with browser devtools offline mode.
- [ ] Going offline **during upload** shows a retry-able message
- [ ] Going offline **during analysis polling** shows a connection message, then recovers when back online
- [ ] Going offline **during checkout** does not lose the user's progress
- [ ] No unhandled promise rejections in the browser console

### 3.8 Invalid questionnaire — *"server-side validation blocks progression to upload; the user can resume an in-progress questionnaire"*
- [ ] Skipping a required question blocks submission
- [ ] Client-side validation is **not** the only gate — confirm the API rejects a hand-crafted incomplete submission
- [ ] An in-progress questionnaire can be resumed

### 3.9 PDF failure — *"on-screen report remains viewable independent of PDF export; PDF generation is retryable without re-running CV or the LLM"*
- [ ] With PDF generation failing, the on-screen report still renders fully
- [ ] Retrying the download succeeds afterwards
- [ ] The retry does **not** re-run CV or the LLM (confirm from logs / elapsed time)

---

## 4. Security spot-checks

Automated coverage is in `backend/tests/security/`; these confirm it holds in the deployed environment.

- [ ] Opening another user's report URL in a private window shows nothing — and looks identical to a nonexistent id (`API_SPEC.md` §13)
- [ ] The session cookie is `HttpOnly` and `Secure` (devtools → Application → Cookies)
- [ ] `document.cookie` in the console does **not** reveal the session token
- [ ] No API response contains a Stripe key, database credential, or session secret
- [ ] Photos are not reachable at a guessable public URL
- [ ] All traffic is HTTPS; no mixed-content warnings
- [ ] A forged webhook (`curl` with a bogus `Stripe-Signature`) returns `401` and unlocks nothing

---

## 5. Cross-browser, responsive, accessibility

- [ ] Chrome — full journey
- [ ] Firefox — full journey
- [ ] Safari — full journey (or explicitly recorded as untested, with a reason)
- [ ] Mobile viewport (375px) — questionnaire, upload, report all usable
- [ ] Tablet viewport (768px)
- [ ] No horizontal page scroll at any width
- [ ] Keyboard-only: the questionnaire is completable with Tab/Enter/arrows
- [ ] Focus is always visible
- [ ] Feature-area images have meaningful `alt` text
- [ ] Dark mode (if the OS is set to it) is legible throughout

---

## 6. `PROJECT_OVERVIEW.md` §11 — success criteria

Each verified explicitly, per TASK-12.8's acceptance criteria.

| # | Success criterion | Verified by | Status |
|---|---|---|---|
| 1 | A real user completes questionnaire → upload → payment → report **without manual intervention** | §2, end to end, by someone not on the build | ⬜ |
| 2 | Produces a structured, branded report over the confirmed feature areas, personalized with questionnaire context | §2.5, §2.6 | ⬜ |
| 3 | Report access is **reliably gated** behind completed payment | §2.3, §3.5, §4 | ⬜ |
| 4 | Deployed in a state the client's team can review, run, and continue developing | Phase 13 | ⬜ |
| 5 | Codebase clean and understandable enough to extend without the original developers | Code review + `CODING_STANDARDS.md` | ⬜ |

> **Criterion 1 is the exit bar** (`CLAUDE.md` §13): *"a real, unassisted user completes questionnaire → upload → analysis → payment → report → PDF download end-to-end on the deployed Replit environment, behaving identically to staging."* An **unassisted** user — someone who did not build this. A developer clicking through their own flow does not satisfy it.

---

## 7. Open items to confirm at this gate

These are not defects; they are decisions still outstanding (`CLAUDE.md` §19). Confirm each is resolved or consciously deferred **before** Phase 13.

| # | Item | Action at this gate |
|---|---|---|
| 4 | Image retention / consent policy | Confirm the position; no deletion logic is built |
| 5 | Max upload size / accepted formats | Confirm 10MB + JPEG/PNG/WebP with the client |
| 11 | Report unlock price | ⚠️ **$19.99 is a placeholder.** Confirm before launch |
| 8 | AI layer reconciliation | Client was told "OpenAI Vision / Rekognition"; a self-hosted LLM was built. **Not yet reconfirmed with the client** |
| 2 / 13.3 | LLM performance on the **Replit** tier | Every number below is developer hardware. Re-run there |
| 9 | PostgreSQL hosting | Decide before deployment (TASK-13.1) |

---

## 8. Recorded results

### Automated gates — run 2026-07-31 (developer machine)

| Gate | Result |
|---|---|
| Backend suite | **✅ pass** — see §9 for the count at time of writing |
| Backend coverage | **✅ 95.8%** (gate: ≥ 80%) |
| Payment + AI-validation critical scopes | **✅ 100%** (gate: 100%) |
| Frontend suite | **✅ 199 passed** |
| Frontend coverage | **✅ 92.6% stmts / 86.6% branches** (gate: ≥ 80%) |

### Performance baseline — measured 2026-07-31, `llama3.2:3b`, CPU-only

| Stage | Median | Range |
|---|---|---|
| CV (MediaPipe + OpenCV), warm | **0.01s** | — |
| LLM generation | **21.3s** | 19.7 – 37.5s |
| **Full pipeline** (CV + LLM + DB) | **22.4s** | single run, `completed` |

🔴 **These numbers are developer hardware, not Replit — TASK-13.3 remains open.**

**Free RAM is the dominant variable, confirmed again by this run.** The same pipeline measured **60.1s on 2026-07-31** with ~430MB free and **22.4s** later the same day with ~2.4GB free — no code change between them. Before attributing slowness to the model, check free memory:

```bash
powershell -NoProfile -Command "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB"
```

### Manual pass

| Date | Sections | Executed by | Result |
|---|---|---|---|
| — | — | — | ⬜ **Not yet executed against staging** |

---

## 9. Sign-off

TASK-12.8 is the final gate before Phase 13. It is complete only when:

- [ ] Every §3 box (the `ARCHITECTURE.md` §10 table) is ticked or has a linked issue
- [ ] Every §6 success criterion is explicitly verified
- [ ] The §2 happy path has been completed by someone who did not build the feature
- [ ] Every §7 open item is resolved or has a named owner and date
- [ ] The `test_stripe_test_mode_scenarios.md` runbook is fully executed (Scenarios 2, 3, 5 are still outstanding there)

**Signed off by:** ____________________  **Date:** ____________

> **Current honest status:** the automated gates and the performance baseline in §8 were executed on 2026-07-31 and pass. **The manual pass in §2–§5 has not been run against a staging environment**, because no staging environment exists yet — that is Phase 13's work (TASK-13.1/13.2). This checklist is therefore *ready to execute*, not *executed*. Do not treat Phase 12 as closing this gate.
