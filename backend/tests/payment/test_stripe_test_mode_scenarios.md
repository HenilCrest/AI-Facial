# Stripe Test-Mode Scenarios (TASK-12.5)

**Status:** Executed — see the [Execution Record](#7-execution-record) for what was run, when, and by whom.
**Scope:** The cross-cutting payment pass beyond TASK-9.9's module tests, covering every scenario in `ARCHITECTURE.md` §10's **payment failure** row.
**Owner:** Backend / whoever runs the pre-release gate.

---

## 1. Why this document exists

Some payment behaviour genuinely cannot be automated. Entering a card on Stripe's hosted Checkout page, closing the tab mid-payment, and letting Stripe's own retry machinery re-deliver an event are all things that happen **inside Stripe's infrastructure and a real browser**, not inside this codebase. Those are the scenarios below.

Everything that *can* be automated already is, and running this manual pass without those in place would be wasted effort. The split:

| Layer | Where | What it proves |
|---|---|---|
| **Real HMAC signature verification** | `tests/payment/test_webhook_signature_verification.py` | Genuinely-signed payloads are accepted; forged, tampered, replayed, and unsigned ones are rejected — using the real `stripe` SDK signing primitive, no mocks |
| **Unlock integrity + idempotency** | `tests/modules/payment/`, `tests/integration/test_full_user_journey.py` | A report is never unlocked without a `succeeded` payment; duplicate deliveries change nothing |
| **Checkout failure mapping** | `tests/modules/payment/test_payment_failure_paths.py` | Stripe SDK errors become actionable `400`s, leaving no stranded rows |
| **This document** | Manual, live Stripe test mode | The hosted Checkout UI, real card outcomes, real webhook delivery over the network |

> **`ARCHITECTURE.md` §10, payment row (the thing being verified):**
> *"Stripe Checkout handles its own failure UI; the backend never unlocks a report without a verified webhook; abandoned checkouts leave the report in a re-attemptable 'pending payment' state."*

---

## 2. Prerequisites

1. **Stripe test-mode keys** in `backend/.env` (never committed — `CLAUDE.md` §14):
   - `STRIPE_SECRET_KEY=sk_test_…`
   - `STRIPE_WEBHOOK_SECRET=whsec_…`
2. **A webhook route into this machine.** Either:
   - `stripe listen --forward-to localhost:8010/api/v1/payments/webhook` (prints the `whsec_…` to paste above), **or**
   - an ngrok tunnel registered in the Stripe dashboard.
3. **Backend and frontend running**, and pointed at each other:
   - backend on the port `.claude/launch.json` defines (currently **8010**)
   - `frontend/.env.local`'s `NEXT_PUBLIC_API_BASE_URL` pointing at that same port

### 🔴 Before you start: confirm nothing stale is listening

This has bitten this project twice and cost days both times (`CLAUDE.md` §19, ninth post-Phase-10 finding — **eight** orphaned uvicorn processes were once found across ports 8000/8001/8012). A stale backend receiving the webhook produces a failure that looks exactly like a hang, and every scenario below will give misleading results.

```bash
netstat -ano | grep LISTENING | grep -E ':80(0[0-9]|1[0-2])'
```

```bash
curl -s http://localhost:4040/api/tunnels
```

Confirm the tunnel forwards to the **same port** the frontend talks to, and that no other uvicorn is alive. After changing `.env`, **fully restart uvicorn** — `Settings` is process-cached, so `--reload` alone will not pick up a new `STRIPE_WEBHOOK_SECRET`.

---

## 3. Test cards

Stripe's official test cards. Any future expiry, any CVC, any postal code.

| Card number | Outcome | Used in |
|---|---|---|
| `4242 4242 4242 4242` | Succeeds | Scenario 1 |
| `4000 0000 0000 0002` | Declined — generic | Scenario 2a |
| `4000 0000 0000 9995` | Declined — insufficient funds | Scenario 2b |
| `4000 0000 0000 0069` | Declined — expired card | Scenario 2c |
| `4000 0025 0000 3155` | Requires 3D Secure authentication | Scenario 5 |

---

## 4. Scenarios

Each scenario states the expected **user-visible** result and the **database state**, because the database is what actually settles whether the invariant held. Run the DB checks with the `analysis_id` from the URL.

```bash
psql "$DATABASE_URL" -c "SELECT fa.id, fa.status, fa.is_unlocked, p.status AS payment_status, p.webhook_confirmed_at FROM facial_analyses fa LEFT JOIN payments p ON p.facial_analysis_id = fa.id WHERE fa.id = '<ANALYSIS_ID>';"
```

---

### Scenario 1 — Successful payment (happy path)

**Steps**
1. Complete the questionnaire, upload a clear single-face photo, reach the payment step.
2. Click through to Stripe Checkout. Pay with `4242 4242 4242 4242`.
3. Let Stripe redirect back to the app.

**Expected**
- [ ] Stripe redirects to `/analysis/{id}?checkout=success&payment_id=…`
- [ ] `stripe listen` shows `checkout.session.completed` → `[200]`
- [ ] Backend logs show `Scheduling analysis pipeline after payment unlock`, then `[Pipeline] START` … `[Pipeline] DONE`
- [ ] The report page renders all **11** feature areas
- [ ] The PDF downloads (first click may return `202` while it renders — retry shortly)
- [ ] **DB:** `payments.status='succeeded'`, `webhook_confirmed_at` set, `is_unlocked=true`, `facial_analyses.status='completed'`

> ⚠️ `is_unlocked=true` **with** `facial_analyses.status='pending'` is the stale-process signature from §2. It is not a slow pipeline — the webhook unlocked and then died before scheduling. Fix the port, then recover manually (see §6).

---

### Scenario 2 — Declined card

Run **2a**, **2b**, and **2c** — they take the same path but confirm Stripe's decline UI is what handles the messaging, not this app.

**Steps**
1. Reach Stripe Checkout for a fresh analysis.
2. Enter the declining card for the variant under test and submit.

**Expected**
- [ ] Stripe's own hosted page shows the decline; **the user is never redirected back to this app**
- [ ] No `checkout.session.completed` is delivered
- [ ] The user can immediately retry with a different card on the same Checkout page
- [ ] **DB:** `payments.status='pending'` (unchanged), `is_unlocked=false`, `facial_analyses.status='pending'`

**Why it matters:** `ARCHITECTURE.md` §10 assigns decline messaging to Stripe deliberately. If this app ever renders its own decline copy, that boundary has been crossed and card-failure detail is flowing somewhere it was designed not to.

---

### Scenario 3 — Abandoned checkout

**Steps**
1. Reach Stripe Checkout for a fresh analysis. **Note the `analysis_id`.**
2. Do *not* pay. Either click Stripe's back arrow, or close the tab outright. Test both.
3. Return to the app and attempt payment again for the same analysis.

**Expected**
- [ ] The back arrow redirects to `/analysis/{id}?checkout=cancelled&payment_id=…`
- [ ] **DB immediately after abandoning:** `payments.status='pending'`, `is_unlocked=false`
- [ ] A **second** `POST /api/v1/payments/checkout` for the same analysis returns `200` with a new `checkout_url` — the analysis is re-attemptable, not wedged
- [ ] Paying that second session unlocks normally
- [ ] After Stripe expires the abandoned session (~24h, or force it with `stripe trigger checkout.session.expired`), that payment row moves to `status='failed'` and the report **stays locked**

---

### Scenario 4 — Duplicate webhook delivery

**Steps**
1. Complete Scenario 1 and note the `evt_…` id from `stripe listen`.
2. Re-deliver it: `stripe events resend <evt_id>`
3. Re-deliver it a third time.

**Expected**
- [ ] Every redelivery returns `[200]` (a non-2xx would make Stripe retry indefinitely)
- [ ] Logs show `duplicate delivery for already-succeeded payment … acknowledging without reapplying`
- [ ] **The CV+LLM pipeline does not run again** — no second `[Pipeline] START` for that analysis
- [ ] **DB:** `unlocked_at` is **unchanged** from the first delivery; still exactly one `payments` row

**Why it matters:** re-running generation per redelivery would burn a full CPU-bound LLM run each time and could overwrite a completed report.

---

### Scenario 5 — 3D Secure / additional authentication

**Steps**
1. Reach Stripe Checkout. Pay with `4000 0025 0000 3155`.
2. **Complete** the authentication challenge Stripe presents.
3. Repeat with a fresh analysis, but **fail** the challenge instead.

**Expected**
- [ ] Completing the challenge behaves exactly as Scenario 1
- [ ] Failing the challenge behaves exactly as Scenario 2 — no unlock
- [ ] **DB (failed challenge):** `is_unlocked=false`

---

### Scenario 6 — Forged webhook (security)

The automated equivalent is in `test_webhook_signature_verification.py`; this confirms it holds over a real network hop, against the running server.

**Steps**
```bash
curl -i -X POST http://localhost:8010/api/v1/payments/webhook -H 'Content-Type: application/json' -H 'Stripe-Signature: t=1,v1=forged' -d '{"type":"checkout.session.completed","data":{"object":{"id":"cs_test_anything"}}}'
```

Then repeat with the `Stripe-Signature` header removed entirely.

**Expected**
- [ ] Both return **`401`**
- [ ] The response body contains **no** secret, key, or stack trace
- [ ] Logs show `Webhook signature verification failed`
- [ ] **DB:** nothing unlocked

---

## 5. Sign-off checklist

`ARCHITECTURE.md` §10's payment row is satisfied only when all three hold:

- [ ] **Stripe handles its own failure UI** — Scenarios 2, 5
- [ ] **The backend never unlocks without a verified webhook** — Scenarios 1, 6
- [ ] **Abandoned checkouts stay re-attemptable** — Scenario 3

Plus the idempotency requirement `API_SPEC.md` §8.9 adds:

- [ ] **Duplicate delivery changes nothing** — Scenario 4

---

## 6. Recovery: a payment succeeded but no report generated

Confirmed real, not hypothetical — 31 analyses accumulated in this state over two days (`CLAUDE.md` §19).

A webhook **retry cannot fix an already-`succeeded` payment**: the handler correctly treats it as a duplicate and returns without acting. Recovery must invoke the pipeline directly:

```bash
cd backend && .venv/Scripts/python.exe -c "from app.core.config import get_settings; from app.modules.analysis.router import run_pipeline_in_background; import uuid; run_pipeline_in_background(uuid.UUID('<ANALYSIS_ID>'), get_settings())"
```

If `facial_analyses.status='processing'`, reset it to `'pending'` **first** — `run_pipeline` only accepts `'pending'`, so a process that died mid-run leaves the row permanently stuck. There is no automatic reaper for this (a known gap, flagged in `CLAUDE.md` §19, not fixed).

---

## 7. Execution record

| Date | Scenarios | Result | Notes |
|---|---|---|---|
| 2026-07-30 | 1 | ✅ Pass | Real test-mode Checkout paid in-browser with `4242…`, real Stripe-delivered `checkout.session.completed`, unlock → CV+LLM → 18-page PDF. Surfaced two real defects, both fixed: the `pipeline_trace(flush=True)` crash, and enrichment `num_predict` truncation (`CLAUDE.md` §19). |
| 2026-07-31 | 1 | ✅ Pass | Re-verified after the orphaned-process fix: webhook `200` → unlock → pipeline scheduled → `completed` → 11 areas → PDF downloaded (`CLAUDE.md` §19, ninth finding). |
| 2026-07-31 | 4, 6 | ✅ Pass (automated equivalent) | Covered by `test_webhook_signature_verification.py` — real HMAC signing, duplicate delivery, forged/tampered/replayed/unsigned rejection. The live-network confirmation of Scenario 6 is still outstanding. |
| — | **2, 3, 5** | ⬜ **Not yet executed** | Require a human in Stripe's hosted Checkout UI. **These are the outstanding items for this task's sign-off** — no automated substitute exists, by definition. |

**Honest status:** Scenario 1 is verified live and repeatedly. Scenarios 4 and 6 are verified automatically against the real signing algorithm, with Scenario 6's over-the-wire check still pending. **Scenarios 2, 3, and 5 have not been run** — they need a person entering cards on Stripe's page, which is exactly why this document exists rather than another test file. Do not mark TASK-12.5 fully signed off until the three unchecked rows are executed and recorded above.
