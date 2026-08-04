# Database Architecture — AI Facial Analysis Platform

**Status:** Draft for implementation — Phase 1 (MVP) scope only
**Depends on:** `PROJECT_OVERVIEW.md`, `REQUIREMENT_ENGINEERING.md`, `ARCHITECTURE.md`
**Legend:** ✅ Confirmed by source documents · 🔵 Design recommendation (not client-specified, follows confirmed tech direction) · 🔴 Open question / unresolved

---

## 1. Purpose

This document is the **logical and relational data model** for the platform. It answers a narrower question than the two documents it depends on:

- `PROJECT_OVERVIEW.md` defines **what** is being built and **why** (business objective, features, scope).
- `ARCHITECTURE.md` defines **how the system is structured** (modules, data flow, component responsibilities, external integrations).
- `DATABASE.md` (this document) defines **how the data behind those modules is organized in PostgreSQL** — entities, columns, relationships, constraints, and indexes — so that the schema is a direct, traceable implementation of the approved architecture.

This document does not restate business requirements or re-litigate architectural decisions (e.g., modular monolith, separation of deterministic CV from generative AI, Stripe-only Phase 1 payments). Those are treated as fixed inputs. Where the architecture leaves something genuinely unresolved (see `ARCHITECTURE.md` §15), this document either designs around it with a flexible/extensible structure or lists it again here as a database-specific open question — it does not resolve it by assumption.

This is intended as the direct precursor to SQLAlchemy models, Alembic migrations, `API_SPEC.md`, and the repository/service layers. No SQL, ORM code, or migration scripts are included here by design — this is the blueprint those artifacts should be generated from.

---

## 2. Database Goals

| Goal | How this schema addresses it |
|---|---|
| **Data integrity** | Foreign keys enforce that a payment, analysis, or report file can never exist without a valid parent record; a report can never appear "unlocked" without a corresponding successful payment. |
| **Consistency** | The structured AI output (`facial_analyses`) is written once per analysis attempt and treated as append-only/locked after creation, matching the architecture's "no re-triggering CV/LLM on checkout retry" requirement. |
| **Normalization** | Each pipeline stage (questionnaire, image, analysis, payment, report file) is its own table with a single clear responsibility — no duplicated or conflicting copies of the same fact. |
| **Extensibility** | Phase 2 features (admin edits, chat assistant, image generation, additional payment providers) attach via new tables or additive columns, never a redesign of existing tables — mirrors the "attach without restructuring" principle from `ARCHITECTURE.md` §14. |
| **Efficient querying** | Indexes are chosen specifically for the two access patterns that matter operationally: "does this user have reports, and which are unlocked" and "does this payment/webhook correspond to a real, pending analysis." |
| **Maintainability** | UUID primary keys, consistent `created_at`/`updated_at` conventions, and explicit status enums keep the schema legible to both engineers and AI coding assistants extending it later. |
| **Auditability** | Payment attempts are preserved (not overwritten) even when a checkout is abandoned or retried, giving a durable trail of what was attempted vs. what succeeded. |

---

## 3. High-Level Database Design

**Why PostgreSQL fits this system:**

- **ACID transactions** matter directly here: the architecture's error-handling strategy explicitly forbids a state where a report is marked unlocked without a confirmed payment record. PostgreSQL's transactional guarantees are what make that invariant enforceable.
- **JSONB support** is a strong fit for the two genuinely variable-shape payloads in this system — the questionnaire responses (branching, so shape varies by path) and the AI-generated structured analysis (evolves as prompts/schema change) — without forcing premature normalization of content that isn't stable yet.
- **Mature relational modeling** (foreign keys, check constraints, partial/unique indexes) is exactly what's needed to keep the payment ↔ analysis ↔ report-file relationships strictly consistent, which is a stated security/integrity concern in `ARCHITECTURE.md` §9.
- **First-class SQLAlchemy + Alembic support** matches the confirmed backend stack (FastAPI) and migration tooling with no adapter friction.

At a high level, the schema follows the same five pipeline stages the architecture defines: **identity → intake (questionnaire + image) → analysis (CV + AI) → payment → report artifact.**

```mermaid
flowchart LR
    U[User / Identity] --> Q[Questionnaire Response]
    U --> IMG[Uploaded Image]
    Q --> FA[Facial Analysis]
    IMG --> FA
    FA --> P[Payment]
    FA --> RF[Report File / PDF]
```

---

## 4. Entity Relationship Diagram (ERD)

Six entities are justified by the confirmed architecture. No entity beyond these is introduced — see §12 for why a standalone `Questionnaire` (definition) table and a standalone `Report` (content) table were deliberately **not** created.

```mermaid
erDiagram
    USERS ||--o{ QUESTIONNAIRE_RESPONSES : submits
    USERS ||--o{ UPLOADED_IMAGES : uploads
    USERS ||--o{ FACIAL_ANALYSES : owns
    QUESTIONNAIRE_RESPONSES ||--o{ FACIAL_ANALYSES : "provides context for"
    UPLOADED_IMAGES ||--o{ FACIAL_ANALYSES : "is analyzed into"
    FACIAL_ANALYSES ||--o{ PAYMENTS : "is gated by"
    FACIAL_ANALYSES ||--o{ REPORT_FILES : "is rendered as"

    USERS {
        uuid id PK
        text email
        timestamptz created_at
        timestamptz last_seen_at
    }
    QUESTIONNAIRE_RESPONSES {
        uuid id PK
        uuid user_id FK
        jsonb responses
        timestamptz completed_at
        timestamptz created_at
    }
    UPLOADED_IMAGES {
        uuid id PK
        uuid user_id FK
        text storage_reference
        text mime_type
        integer file_size_bytes
        text validation_status
        text rejection_reason
        timestamptz created_at
    }
    FACIAL_ANALYSES {
        uuid id PK
        uuid user_id FK
        uuid questionnaire_response_id FK
        uuid uploaded_image_id FK
        jsonb measurements
        jsonb analysis_content
        text schema_version
        text prompt_version
        text status
        boolean is_unlocked
        timestamptz unlocked_at
        timestamptz created_at
        timestamptz updated_at
    }
    PAYMENTS {
        uuid id PK
        uuid facial_analysis_id FK
        text provider
        text provider_checkout_session_id
        text provider_payment_intent_id
        integer amount_cents
        text currency
        text status
        timestamptz webhook_confirmed_at
        timestamptz created_at
    }
    REPORT_FILES {
        uuid id PK
        uuid facial_analysis_id FK
        text storage_reference
        text template_version
        text status
        integer file_size_bytes
        timestamptz generated_at
    }
```

---

## 5. Database Tables

### 5.1 `users`

#### Purpose
Anchors identity/ownership for all downstream records, so that questionnaire responses, images, analyses, and reports can be scoped to "belongs to this user" — required by `ARCHITECTURE.md` §9 ("every report, analysis, or PDF fetch must verify ownership against the authenticated session/user"). **✅ Resolved (supersedes the note below and §13, Open Question 1):** per `BRD.md` §9/§11, this table now anchors a real, account-based identity — a user signs up with an email and password before any downstream record can be created — not a guest/anonymous session.

#### Columns

| Column | Type | Nullable | Default | Constraints |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | Primary Key |
| `email` | TEXT | No | — | Unique |
| `password_hash` | TEXT | No | — | Salted hash (bcrypt/argon2) — never a plaintext or reversibly-encrypted password |
| `created_at` | TIMESTAMPTZ | No | `now()` | — |
| `last_seen_at` | TIMESTAMPTZ | Yes | — | — |

#### Primary Key
`id`

#### Foreign Keys
None

#### Unique Constraints
`email` (now required and unique — every row corresponds to a real registered account, not an optionally-anonymous one)

#### Check Constraints
None at this stage

#### Indexes
- Unique index on `email`

#### Relationships
- One-to-many → `questionnaire_responses`, `uploaded_images`, `facial_analyses`

#### Notes
🔴 **Migration note:** the current implementation (`backend/app/db/models/user.py`) still has `email` nullable and no `password_hash` column at all, matching the now-superseded anonymous-session design. Moving to this shape is a breaking schema change for any existing anonymous rows — see `TASKS.md` Phase 5 for the migration task. No additional credential/session-token table is needed for Phase 1; the session mechanism remains a signed cookie (`ARCHITECTURE.md` §4.2a, §9), only the identity it authenticates is no longer anonymous.

---

### 5.2 `questionnaire_responses`

#### Purpose
Persists the branching onboarding questionnaire answers, which the AI layer uses as personalization context (`ARCHITECTURE.md` §4.3, §6).

#### Columns

| Column | Type | Nullable | Default | Constraints |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | Primary Key |
| `user_id` | UUID | No | — | Foreign Key → `users.id` |
| `responses` | JSONB | No | — | Must be a non-empty object (check) |
| `completed_at` | TIMESTAMPTZ | Yes | — | — |
| `created_at` | TIMESTAMPTZ | No | `now()` | — |

#### Primary Key
`id`

#### Foreign Keys
`user_id` → `users.id` (ON DELETE RESTRICT)

#### Unique Constraints
None

#### Check Constraints
`responses` is a non-null, non-empty JSON object

#### Indexes
- Index on `user_id`

#### Relationships
- Many-to-one → `users`
- One-to-many → `facial_analyses` (a user may retry the flow, producing more than one response set over time)

#### Notes
🔵 The **structure/branching logic of the questionnaire itself** (question text, branch rules) is treated as application-level configuration, not a database-driven entity — no source document confirms the question set needs to be dynamically editable via the database. Only the **answers** are persisted. If the client later wants an editable/admin-managed question set, that would introduce a `questionnaire_templates` table in Phase 2 without touching this table.

---

### 5.3 `uploaded_images`

#### Purpose
Stores metadata and a storage reference for the user's uploaded facial photo (`ARCHITECTURE.md` §4.4). The binary image itself lives in file storage, not the database.

#### Columns

| Column | Type | Nullable | Default | Constraints |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | Primary Key |
| `user_id` | UUID | No | — | Foreign Key → `users.id` |
| `storage_reference` | TEXT | Yes | — | Not empty when set; required unless `validation_status = 'rejected'` (check) |
| `mime_type` | TEXT | No | — | — |
| `file_size_bytes` | INTEGER | No | — | > 0 (check) |
| `validation_status` | TEXT (enum) | No | `'pending'` | One of: `pending`, `valid`, `rejected` |
| `rejection_reason` | TEXT | Yes | — | — |
| `created_at` | TIMESTAMPTZ | No | `now()` | — |

#### Primary Key
`id`

#### Foreign Keys
`user_id` → `users.id` (ON DELETE RESTRICT)

#### Unique Constraints
None

#### Check Constraints
- `file_size_bytes > 0`
- `validation_status IN ('pending','valid','rejected')`
- `validation_status = 'rejected' OR storage_reference IS NOT NULL` (migration `979cdba51603`)

#### Indexes
- Index on `user_id`
- Index on `validation_status` (operational/monitoring queries)

#### Relationships
- Many-to-one → `users`
- One-to-many → `facial_analyses` (an image can be reused across a failed-then-retried analysis attempt)

#### Notes
🔴 `storage_reference` is deliberately abstract (a key/path/URL, not a specific format) because whether storage is Replit-native or an external object store is unresolved (`ARCHITECTURE.md` §15, item 3). No EXIF/GPS or raw binary data is stored in the database — that stripping happens at the application layer per `ARCHITECTURE.md` §9.

**Client-directed change (2026-08-04):** Failed photo validation does **not**
write an object to storage and does **not** create an `uploaded_images` row.
The API returns `422` with the rejection message and per-guideline outcomes
in `errors` so the UI can still render the checklist. Only photos that
pass every check are stored (R2 / local) and persisted as `valid`. The
nullable `storage_reference` column remains for any older rejected rows
created before this change.

---

### 5.4 `facial_analyses`

#### Purpose
The single structured record produced by the CV + AI pipeline — deterministic measurements from MediaPipe/OpenCV plus generative content from the AI layer — described in `ARCHITECTURE.md` §6 as "the single source of truth consumed by the on-screen report, the PDF generator, and — in Phase 2 — the admin editing panel and the chat assistant." This table **is** the report's content; there is no separate content-bearing "Report" table (see §12 for rationale).

#### Columns

| Column | Type | Nullable | Default | Constraints |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | Primary Key |
| `user_id` | UUID | No | — | Foreign Key → `users.id` |
| `questionnaire_response_id` | UUID | No | — | Foreign Key → `questionnaire_responses.id` |
| `uploaded_image_id` | UUID | No | — | Foreign Key → `uploaded_images.id` |
| `measurements` | JSONB | Yes | — | Populated once CV stage completes |
| `analysis_content` | JSONB | Yes | — | Populated once AI stage completes |
| `schema_version` | TEXT | No | — | Not empty |
| `prompt_version` | TEXT | Yes | — | — |
| `status` | TEXT (enum) | No | `'pending'` | One of: `pending`, `processing`, `completed`, `failed` |
| `is_unlocked` | BOOLEAN | No | `false` | — |
| `unlocked_at` | TIMESTAMPTZ | Yes | — | Required if `is_unlocked = true` (check) |
| `created_at` | TIMESTAMPTZ | No | `now()` | — |
| `updated_at` | TIMESTAMPTZ | No | `now()` | — |

#### Primary Key
`id`

#### Foreign Keys
- `user_id` → `users.id` (ON DELETE RESTRICT)
- `questionnaire_response_id` → `questionnaire_responses.id` (ON DELETE RESTRICT)
- `uploaded_image_id` → `uploaded_images.id` (ON DELETE RESTRICT)

#### Unique Constraints
None (see Notes — retry semantics are intentional)

#### Check Constraints
- `status IN ('pending','processing','completed','failed')`
- `is_unlocked = false OR unlocked_at IS NOT NULL`

#### Indexes
- Index on `user_id` (dashboard "my reports" queries)
- Composite index on `(user_id, created_at DESC)` (dashboard listing, most-recent-first)
- Index on `is_unlocked` (filtering unlocked vs. locked reports)
- Index on `status` (operational monitoring of failed/stuck analyses)

#### Relationships
- Many-to-one → `users`, `questionnaire_responses`, `uploaded_images`
- One-to-many → `payments`, `report_files`

#### Notes
✅ `is_unlocked` is a **denormalized flag**, intentionally duplicating information derivable from `payments`. This directly supports `ARCHITECTURE.md` §10's requirement that "no partial/inconsistent state should be visible to the user (e.g. a report marked unlocked without a corresponding confirmed payment record)" — the flag must only ever be flipped inside the same transaction that records a successful payment webhook, never independently. See §8 for the integrity rule.

🔵 No uniqueness constraint ties one `uploaded_image_id`/`questionnaire_response_id` pair to exactly one analysis row, because a failed analysis attempt may be retried, producing a second row against the same inputs. This is a deliberate design choice, not an oversight — see §13, Open Question "Report regeneration policy," which this structure already accommodates without further schema change once the client's exact policy is confirmed.

---

### 5.5 `payments`

#### Purpose
Records payment attempts (Stripe for Phase 1) against a specific analysis, and gates report unlock. Matches `ARCHITECTURE.md` §4.7 and §8's requirement for idempotent, webhook-driven unlocking, and §10's requirement that abandoned checkouts remain re-attemptable.

#### Columns

| Column | Type | Nullable | Default | Constraints |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | Primary Key |
| `facial_analysis_id` | UUID | No | — | Foreign Key → `facial_analyses.id` |
| `provider` | TEXT | No | `'stripe'` | Not empty |
| `provider_checkout_session_id` | TEXT | No | — | Unique |
| `provider_payment_intent_id` | TEXT | Yes | — | Unique when present |
| `amount_cents` | INTEGER | No | — | > 0 (check) |
| `currency` | TEXT (3) | No | — | ISO 4217 format |
| `status` | TEXT (enum) | No | `'pending'` | One of: `pending`, `succeeded`, `failed`, `refunded` |
| `webhook_confirmed_at` | TIMESTAMPTZ | Yes | — | Required if `status = 'succeeded'` (check) |
| `created_at` | TIMESTAMPTZ | No | `now()` | — |
| `updated_at` | TIMESTAMPTZ | No | `now()` | — |

#### Primary Key
`id`

#### Foreign Keys
`facial_analysis_id` → `facial_analyses.id` (ON DELETE RESTRICT)

#### Unique Constraints
- `provider_checkout_session_id`
- `provider_payment_intent_id` (when not null)
- A partial uniqueness rule ensuring **at most one `succeeded` payment per `facial_analysis_id`** (described here at the design level; enforced via a partial unique index in implementation, not a plain column-level constraint)

#### Check Constraints
- `amount_cents > 0`
- `status IN ('pending','succeeded','failed','refunded')`
- `status <> 'succeeded' OR webhook_confirmed_at IS NOT NULL`

#### Indexes
- Index on `facial_analysis_id`
- Unique index on `provider_checkout_session_id` (webhook lookup path)
- Index on `status` (reconciliation/monitoring queries)

#### Relationships
- Many-to-one → `facial_analyses`

#### Notes
✅ `provider` is a plain text column rather than a hardcoded assumption of Stripe-only forever — this directly supports the Phase 2 PayPal addition described in `ARCHITECTURE.md` §14 ("implemented behind the same payment-module abstraction... only the checkout adapter changes") without any schema change.

🔵 Multiple rows per `facial_analysis_id` are expected and intentional (retries, abandoned checkouts). The application/service layer — not the database — is responsible for treating only a `succeeded` row as authoritative when flipping `facial_analyses.is_unlocked`.

---

### 5.6 `report_files`

#### Purpose
Represents a generated, downloadable PDF artifact rendered from a `facial_analyses` row (`ARCHITECTURE.md` §4.8). Kept separate from `facial_analyses` because PDF generation is explicitly described as independently retryable and template-versioned, with its own failure mode distinct from the AI pipeline.

#### Columns

| Column | Type | Nullable | Default | Constraints |
|---|---|---|---|---|
| `id` | UUID | No | `gen_random_uuid()` | Primary Key |
| `facial_analysis_id` | UUID | No | — | Foreign Key → `facial_analyses.id` |
| `storage_reference` | TEXT | Yes | — | Required if `status = 'generated'` (check) |
| `template_version` | TEXT | No | — | Not empty |
| `status` | TEXT (enum) | No | `'pending'` | One of: `pending`, `generated`, `failed` |
| `file_size_bytes` | INTEGER | Yes | — | — |
| `generated_at` | TIMESTAMPTZ | Yes | — | — |
| `created_at` | TIMESTAMPTZ | No | `now()` | — |

#### Primary Key
`id`

#### Foreign Keys
`facial_analysis_id` → `facial_analyses.id` (ON DELETE RESTRICT)

#### Unique Constraints
None

#### Check Constraints
- `status IN ('pending','generated','failed')`
- `status <> 'generated' OR storage_reference IS NOT NULL`

#### Indexes
- Index on `facial_analysis_id`
- Composite index on `(facial_analysis_id, created_at DESC)` (fetch the latest successfully generated file)

#### Relationships
- Many-to-one → `facial_analyses`

#### Notes
🔵 Multiple rows per analysis are expected: a failed render can be retried without disturbing the underlying analysis content, and a future template change can regenerate a newer-versioned file alongside the old one. `template_version` directly addresses `ARCHITECTURE.md` §15's open item on PDF template versioning — the column exists so the policy can be defined later without a schema change.

---

## 6. Relationships

| Relationship | Cardinality | Why it exists |
|---|---|---|
| User → Questionnaire Response | One-to-many | A user may attempt the flow more than once (e.g., after a failed analysis), each attempt producing its own response set. |
| User → Uploaded Image | One-to-many | Same reasoning — a user may upload more than one photo across attempts. |
| User → Facial Analysis | One-to-many | Ownership anchor for dashboard scoping and access control (`ARCHITECTURE.md` §9). |
| Questionnaire Response → Facial Analysis | One-to-many (typically one-to-one in practice) | Each analysis run is generated using exactly one completed questionnaire response as personalization context. |
| Uploaded Image → Facial Analysis | One-to-many | An image feeds the CV pipeline for a given analysis attempt; a retried attempt may reuse the same image. |
| Facial Analysis → Payment | One-to-many | Payment gates access to a specific analysis; multiple payment attempts (abandoned, retried) can exist, but only one should ever succeed. |
| Facial Analysis → Report File | One-to-many | A given analysis's content can be rendered into a PDF more than once (retry after failure, future re-render under a new template). |

No many-to-many relationships are required anywhere in this schema — every relationship in the confirmed MVP scope reduces cleanly to one-to-many, which keeps the model simple and avoids unnecessary join tables.

---

## 7. Data Lifecycle

```
Questionnaire Response  (created — user answers)
        ↓
Uploaded Image           (created — user uploads photo, validated)
        ↓
Facial Analysis           (created in 'pending' → 'processing';
                            measurements written after CV stage;
                            analysis_content written after AI stage;
                            status → 'completed' or 'failed')
        ↓
Payment                  (created 'pending' at checkout initiation;
                           updated → 'succeeded' only via confirmed webhook;
                           Facial Analysis.is_unlocked flipped in the
                           same transaction as the successful update)
        ↓
Report File              (created only after is_unlocked = true;
                           status 'pending' → 'generated' or 'failed';
                           retryable independently of the row above)
```

**Stage-by-stage data behavior:**

- **Questionnaire Response** — created once per attempt; not modified afterward except to set `completed_at`.
- **Uploaded Image** — created on upload; `validation_status` is the only field expected to change post-creation (pending → valid/rejected).
- **Facial Analysis** — created as soon as a validated image + completed questionnaire exist; `measurements` and `analysis_content` are populated by their respective pipeline stages, and the row is effectively locked (read-only) once `status = 'completed'`, matching `ARCHITECTURE.md` §5's requirement that persisted analysis prevents re-running CV/LLM on checkout retries.
- **Payment** — one or more rows created per analysis as checkout is attempted; only a webhook-confirmed event updates `status = 'succeeded'` and, transactionally, `facial_analyses.is_unlocked = true`.
- **Report File** — created only after unlock; independently retryable without touching any upstream table.

---

## 8. Data Integrity Strategy

- **Foreign keys everywhere a record depends on a parent** (`questionnaire_response_id`, `uploaded_image_id`, `user_id`, `facial_analysis_id`) — no orphaned child record can exist.
- **`ON DELETE RESTRICT`** is the default posture across all foreign keys. Given payment and biometric-adjacent data is involved, silent cascading deletes are avoided; any deletion policy should be an explicit, intentional application-level operation once a retention policy is confirmed (see §13).
- **Cascading rules are deliberately conservative** in Phase 1: nothing cascades automatically. If a retention/purge policy is defined later, it should be implemented as an explicit, auditable process — not a blanket `ON DELETE CASCADE`.
- **Unique constraints** prevent duplicate webhook processing (`provider_checkout_session_id`, `provider_payment_intent_id`) and duplicate identity rows (`email`).
- **Check constraints** enforce state consistency directly in the schema: a payment can't claim `succeeded` without a webhook timestamp; an analysis can't claim `is_unlocked` without an unlock timestamp; a report file can't claim `generated` without a storage reference.
- **Transactions** are the mechanism that ties `payments.status = 'succeeded'` and `facial_analyses.is_unlocked = true` together atomically — this pairing must never be split across two separate commits, or the exact inconsistency `ARCHITECTURE.md` §10 warns against becomes possible.
- **Referential integrity** is maintained end-to-end: a `report_files` row can never reference a `facial_analyses` row that isn't `completed`, and application logic should enforce that a `report_files` row is never created while `is_unlocked = false` (a database-level check across two tables isn't practical in plain PostgreSQL without a trigger, so this is flagged as an application-layer invariant, not purely a schema one).

---

## 9. Indexing Strategy

| Index | Table | Purpose |
|---|---|---|
| `(user_id)` | `questionnaire_responses`, `uploaded_images`, `facial_analyses` | Every foreign key to `users` is indexed — these are the joins that back every "my data" query. |
| `(user_id, created_at DESC)` | `facial_analyses` | Directly supports the dashboard's core query: a user's reports, most recent first. |
| `(is_unlocked)` | `facial_analyses` | Supports filtering a user's reports into "ready to view" vs. "awaiting payment" without a join to `payments`. |
| `(status)` | `facial_analyses`, `uploaded_images` | Operational queries — finding stuck/failed analyses or rejected uploads for monitoring, not user-facing. |
| Unique `(provider_checkout_session_id)` | `payments` | This is the exact field Stripe's webhook payload is matched against; must be fast and must be unique to guard against duplicate webhook delivery. |
| Unique `(provider_payment_intent_id)` | `payments` | Secondary Stripe-side identifier, same rationale. |
| `(facial_analysis_id)` | `payments`, `report_files` | Every "does this analysis have a successful payment / a generated file" lookup joins through here. |
| `(facial_analysis_id, created_at DESC)` | `report_files` | Fetching the most recent successfully generated PDF for a given analysis. |

No indexes are proposed on JSONB content (`measurements`, `analysis_content`, `responses`) — nothing in the confirmed scope requires querying *inside* these payloads (e.g., "find all analyses where skin score > X"). If that requirement emerges later, a targeted GIN index on the specific JSONB path can be added without a schema redesign.

---

## 10. Security & Privacy

- **Facial images are sensitive biometric-adjacent data.** The database never stores raw image bytes — only a `storage_reference` to the file storage layer. This limits the blast radius of a database-level compromise, though it does not eliminate biometric sensitivity, which still requires legal/consent handling at the application/policy level (unresolved — see `ARCHITECTURE.md` §15, item 2).
- **Analysis content (`facial_analyses.analysis_content`)** is arguably the most sensitive payload in the system — it's a synthesized, personal characterization of someone's face. It should be treated with the same access discipline as the image itself: readable only by its owning user (and, in Phase 2, an authorized admin), never exposed via a guessable identifier (hence UUID primary keys, not sequential integers — see §12).
- **Payment data.** No card numbers, bank details, or other PCI-scope data are stored anywhere in this schema — only Stripe's own opaque identifiers (`provider_checkout_session_id`, `provider_payment_intent_id`) and non-sensitive metadata (amount, currency, status). PCI compliance scope stays entirely with Stripe, by design.
- **PII.** `users.email` is the only PII field in the schema. **✅ Resolved (supersedes the guest/anonymous framing below):** per `BRD.md` §9/§11, `email` is now required and unique, not nullable — every account is real, not a guest/anonymous session. No other table stores name, address, or other identifying information.
- **Password storage.** `users.password_hash` is a salted hash (bcrypt/argon2) only — never a plaintext or reversibly-encrypted password. It must never appear in logs, error responses, or client-visible API payloads.
- **Encryption at rest** should be enabled at the PostgreSQL/hosting layer (whether Replit-managed or an external managed instance — unresolved, see §13). This is a hosting-configuration concern, not a schema concern, but is called out here because the data sensitivity above makes it a firm recommendation rather than a nice-to-have.
- **Access control** is enforced at the application layer (every query scoped by authenticated `user_id`), but the schema supports this cleanly: every user-owned table carries a direct `user_id` (or, for `payments`/`report_files`, a traceable path back to one via `facial_analysis_id`), so ownership checks never require ambiguous joins.
- **Data retention.** No retention or deletion policy has been confirmed by the client (`ARCHITECTURE.md` §15, item 2). This schema does not implement soft-delete columns or TTL logic preemptively, since inventing a retention behavior without client confirmation risks either over-retaining sensitive biometric data or deleting something the client expected kept. This is listed again as an open question in §13.

---

## 11. Future Database Evolution (Phase 2)

The schema is deliberately structured so each deferred feature in `PROJECT_OVERVIEW.md` §3/§15 attaches as an **addition**, not a rework:

- **Admin Panel** — Add an `admin_users` table (or a role column on `users`) plus a `facial_analysis_edits` audit table (`facial_analysis_id`, `editor_id`, `field_changed`, `previous_value`, `new_value`, `edited_at`). Edits still ultimately update `facial_analyses.analysis_content`, preserving it as the single content source of truth — the audit table just adds traceability.
- **AI Chat Assistant** — Add `chat_sessions` and `chat_messages` tables, each referencing `facial_analysis_id` as conversational context. No existing table changes.
- **Hairstyle / Outfit Generation, Aging Simulation** — Add a single `generated_media_assets` table (`facial_analysis_id`, `asset_type` enum: `hairstyle`/`outfit`/`aging`, `storage_reference`, `generation_params` JSONB, `created_at`). One new table covers all three visual-generation features, each linked back to the existing analysis record.
- **Analytics (Meta Pixel / GTM)** — Per `ARCHITECTURE.md` §14, this is frontend-instrumentation and requires **no backend/database change**. If a backend event log is later wanted for internal reporting, a generic `analytics_events` table (`event_type`, `user_id`, `facial_analysis_id` nullable, `payload` JSONB, `occurred_at`) would be additive.
- **Email Notifications** — Add a `notification_log` table (`user_id`, `event_type`, `channel`, `sent_at`, `status`) subscribing to events already present in the flow (analysis completed, payment succeeded) — no new upstream events need to be introduced.
- **Additional Payment Providers (e.g., PayPal)** — Already accommodated: `payments.provider` is a plain text column, not a hardcoded Stripe assumption. A new provider is a new value in that column plus, if needed, additional nullable provider-specific ID columns — no structural change.

In every case above, the existing six tables remain untouched. This is the direct payoff of keeping `facial_analyses.analysis_content` as the one canonical content record from the start.

---

## 12. Database Design Decisions

| Decision | Reason |
|---|---|
| **UUID primary keys** (not sequential integers) | Prevents enumeration of other users' reports/payments via guessable IDs — directly supports the "no access via a guessed or shared identifier" requirement in `ARCHITECTURE.md` §9. |
| **JSONB for `measurements`, `analysis_content`, `responses`** | These payloads are AI-generated or branching-dependent and evolve in shape over time; JSONB avoids forcing a rigid column-per-field structure onto content that isn't stable, while `schema_version`/`prompt_version` columns keep it traceable. |
| **No standalone `Report` content table** | `ARCHITECTURE.md` §13 explicitly names the structured analysis JSON as "the single source of truth for a report" consumed by the on-screen view, the PDF, and Phase 2 admin/chat features. A separate `Report` table holding content would duplicate `facial_analyses` and create two places that could drift out of sync. `facial_analyses` *is* the report's data; `report_files` covers only the PDF artifact, which has a genuinely distinct lifecycle. |
| **No standalone `Questionnaire` (definition) table** | No source document confirms the question set/branching rules need to live in the database rather than application configuration — only the user's *answers* are a database concern in the confirmed scope. |
| **Denormalized `is_unlocked` boolean on `facial_analyses`** | Enables fast dashboard filtering without a join to `payments` on every request, while the check constraint and transactional-update rule (§8) prevent it from drifting out of sync with actual payment state. |
| **Separate `payments` table (not a status column on `facial_analyses`)** | Payment has its own retry/failure lifecycle (abandoned checkouts, multiple attempts) that would otherwise force `facial_analyses` to awkwardly represent multiple payment attempts in one row. |
| **Separate `report_files` table (not columns on `facial_analyses`)** | PDF generation is explicitly independently retryable and template-versioned per `ARCHITECTURE.md` §10 — coupling it to the analysis row would block re-rendering without touching unrelated AI content. |
| **No hard-coded cascading deletes** | Payment and biometric-adjacent data warrant an explicit, confirmed retention policy rather than an assumed one; see §13. |
| **Normalized (not wide/flattened) design** | Matches the modular monolith architecture goal — CV/AI, payment, and file-generation concerns stay independently evolvable, each behind its own table, mirroring the module boundaries in `ARCHITECTURE.md` §4. |

---

## 13. Open Questions

The following are genuine, unresolved database-design questions surfaced while designing this schema against the source documents. None have been answered by assumption above; the schema is structured to absorb whichever answer emerges without requiring a redesign.

1. ~~**Authentication strategy** — affects what columns `users` ultimately needs (password hash? magic-link token table? anonymous-session-upgrade fields?). Currently modeled as a minimal identity anchor only.~~ **Resolved:** account-based, password-hash authentication (§5.1) — see `ARCHITECTURE.md` §4.2a/§9 and `BRD.md` §9/§11. No additional credential table is needed; `password_hash` on `users` is sufficient for Phase 1.
2. **Image and analysis retention/deletion policy** — no consent or retention timeline has been confirmed for facial photos or derived analysis content, despite their sensitivity. No soft-delete or TTL mechanism has been added pending this.
3. **File storage backend** — Replit-native vs. an external object store determines whether `storage_reference` is a simple key or a full signed URL, and whether a URL-signing step is needed at read time.
4. **Report/schema versioning policy** — `schema_version` is captured, but there's no confirmed policy for how (or whether) older-schema reports get migrated forward vs. rendered as-is indefinitely.
5. **AI prompt versioning granularity** — `prompt_version` is captured, but whether full prompt text needs to be stored for reproducibility (vs. just a version label) is unconfirmed.
6. **PDF template versioning** — `template_version` is captured on `report_files`, but there's no confirmed policy for how template definitions themselves are tracked or where they're stored.
7. **Report/analysis regeneration policy** — whether a user may resubmit a new photo/questionnaire to produce a new `facial_analyses` row (as this schema currently allows) or whether one attempt is meant to be final.
8. **Audit logging requirements** — no confirmed need yet for tracking access or changes beyond what's needed for Phase 2 admin edits (currently addressed only as a Phase 2 evolution proposal in §11).
9. **Soft delete vs. hard delete** — no policy confirmed; this schema currently assumes neither and defers the decision.
10. **PostgreSQL hosting** — Replit-managed vs. external managed instance is unresolved (`ARCHITECTURE.md` §15, item 9), which affects encryption-at-rest and backup assumptions noted in §10.
11. ~~**Guest vs. authenticated-only flow** — affects whether `users.email` is ever required or can remain permanently null for a given account.~~ **Resolved:** authenticated-only. There is no guest/anonymous flow; `users.email` is required and unique (§5.1).
12. **Multi-currency/multi-region payment requirements** — `payments.currency` is modeled generically, but no confirmed list of supported markets/currencies exists yet (`REQUIREMENT_ENGINEERING.md` §13).

---

*This document should be revisited once the Open Questions above are resolved, and again before Phase 2 implementation begins — consistent with the review cadence already established in `ARCHITECTURE.md`.*
