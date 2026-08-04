# Onboarding Questionnaire Specification
### AI Facial Analysis Platform — Source of Truth (v1.0)

---

## 0. Finding: Does the documentation already define the questionnaire?

**No.** The project documents *confirm the existence and constraints* of the questionnaire but do **not** define its actual question content:

| Confirmed by docs | Source |
|---|---|
| Exactly **23 questions**, with branching logic | `PRD.md` FR-001/FR-002, `CLIENT_DISCUSSION_QA` |
| Served as versioned **application config**, not a DB table (only *answers* are persisted, as JSONB) | `DATABASE.md` §5.2, `API_SPEC.md` §8.1 |
| Must be completed before photo upload; answers become AI prompt context | `PRD.md` FR-003/FR-004, `ARCHITECTURE.md` §4.3/§6 |
| Report must always cover **all 11 feature areas** (Hair, Brows, Eyes, Nose, Cheeks, Jaw, Lips, Chin, Skin, Neck, Ears) — the questionnaire personalizes *depth/emphasis*, not *which sections exist* | `TESTING_PLAN.md` §5.3, `CLIENT_DISCUSSION_QA` |
| One worked example: `q_skin_concerns` (single-select: Skin texture / Facial symmetry / Aging / Other) branching to `q_aging_timeline`, and a `q_lifestyle` multi-select (Smoker, High sun exposure, …) | `API_SPEC.md` §8.1/§8.2 |

Everything beyond that single example — the other ~22 questions, grouping, full branching tree, and prompt/report mapping — is **undefined** and must be designed. This document does that design work, and folds in the one confirmed example (`q_skin_concerns` → renamed `q_concern_areas`/`q_aging_signs` below to fit the broader structure) rather than discarding it.

---

## 1. Design Principles Applied

1. Every question must earn its place by improving **prompt quality, personalization, recommendation quality, or report prioritization** (Requirement #2). If it doesn't, it's cut — see §8.
2. The questionnaire personalizes **tone, emphasis, and recommendation type**. It never removes a feature area from the report — all 11 are always analyzed (architectural constraint above).
3. Sensitive fields (ethnicity, gender) are optional-leaning, framed with a stated purpose, and never used to gate access or exclude a user from full analysis.
4. Branching exists only where an answer makes a *following* question irrelevant or shapes prompt behavior — not for its own sake.

---

## 2. Final Section Groups

| Order | Section | # Questions | Purpose |
|---|---|---|---|
| 1 | **About You** | 3 | Calibration context for CV norms and tone |
| 2 | **Your Goals** | 3 | Drives prioritization + recommendation-type filtering |
| 3 | **Concern Deep-Dive** | 3 (conditional) | Turns selected concern areas into specific, usable prompt detail |
| 4 | **Skin** | 7 | Skin is the highest-variance, highest-personalization feature area |
| 5 | **Hair** | 3 | Hair/hairline concerns + facial-hair context for jaw/chin visibility |
| 6 | **Lifestyle** | 2 | Aging/skin-quality risk factors |
| 7 | **History & Additional Context** | 2 | Avoids redundant recommendations; free-text catch-all |
| | **Total** | **23** | Matches `PRD.md` FR-001 exactly |

---

## 3. Full Questionnaire Specification

Legend: **Req** = Required, **Opt** = Optional. DB field = key under `questionnaire_responses.responses` (JSONB, per `DATABASE.md` §5.2).

### Section 1 — About You

| Field | Q1 | Q2 | Q3 |
|---|---|---|---|
| **ID** | `q_gender` | `q_age_range` | `q_ethnicity` |
| **Text** | "How do you identify?" | "What's your age range?" | "What best describes your ethnic background? *(optional — helps us calibrate facial-proportion norms accurately for you)*" |
| **Why it exists** | Facial-proportion norms and beard/jaw visibility differ by presentation; also gates `q_facial_hair` (see branching §5) | Aging-related skin/structural interpretation is age-relative; a 22-year-old and a 55-year-old need different aging commentary | Some CV proportion baselines (e.g. nasal bridge width norms) are documented to vary by ancestry; omitting this forces one generic (biased) baseline for everyone |
| **Input Type** | Radio | Dropdown | Dropdown |
| **Required** | Req | Req | **Opt** |
| **Validation** | One of enum | One of enum | One of enum or "Prefer not to say" |
| **Default** | None | None | "Prefer not to say" |
| **Options** | Male / Female / Non-binary / Prefer not to say | Under 18*(routes to guardian/consent flow — see §7 open item)* / 18–24 / 25–34 / 35–44 / 45–54 / 55+ | East Asian / South Asian / Black / White / Hispanic/Latino / Middle Eastern / Mixed / Other / Prefer not to say |
| **DB field** | `q_gender` | `q_age_range` | `q_ethnicity` |
| **Used in AI Prompt** | Yes | Yes | Yes (only if answered) |
| **Used in Report** | Yes (tone) | Yes (Skin, aging framing) | Yes (Nose, Cheeks, Jaw proportion calibration) |
| **Related Sections** | All (tone), Jaw/Chin (beard branch) | Skin, all aging commentary | Nose, Cheeks, Jaw, overall proportion baseline |

### Section 2 — Your Goals

| Field | Q4 | Q5 | Q6 |
|---|---|---|---|
| **ID** | `q_goal` | `q_concern_areas` | `q_procedure_openness` |
| **Text** | "What brings you here today?" | "Which areas concern you most? *(choose up to 3)*" | "How open are you to different types of improvements?" |
| **Description** | Sets overall intent/tone for the report narrative | The single highest-leverage personalization input — drives which 1–3 of the 11 feature areas get deep-dive follow-ups and priority placement in the report | Filters the *type* of recommendation the LLM is allowed to suggest |
| **Why it exists** | "General curiosity" vs. "preparing for an event" vs. "researching a procedure" changes recommendation framing and urgency | Directly implements Requirement #3 (report prioritization) — without this, every report treats all 11 areas as equally emphasized, which reads as generic | Prevents the report from recommending surgery to someone who explicitly wants non-invasive guidance only (and vice versa) |
| **Input Type** | Radio | Checkbox (max 3) | Radio |
| **Required** | Req | Req | Req |
| **Validation** | One of enum | 1–3 selections, no more | One of enum |
| **Default** | None | None | "Open to any options" |
| **Options** | General curiosity / Preparing for a specific event / Considering cosmetic treatment / Skincare & grooming improvement | Hair / Brows / Eyes / Nose / Cheeks / Jaw / Lips / Chin / Skin / Neck / Ears *(exactly the 11 confirmed feature areas)* | Natural / non-invasive only / Open to minor treatments (skincare, dermal) / Open to any options including surgical |
| **DB field** | `q_goal` | `q_concern_areas` (array) | `q_procedure_openness` |
| **Used in AI Prompt** | Yes | Yes | Yes |
| **Used in Report** | Yes | Yes | Yes |
| **Related Sections** | All (framing) | The 1–3 selected areas get priority ordering + expanded detail; all 11 are still generated | Recommendations subsection of every feature area |

### Section 3 — Concern Deep-Dive *(conditional, repeats per selection in Q5)*

| Field | Q7 | Q8 | Q9 |
|---|---|---|---|
| **ID** | `q_concern_detail_1` | `q_concern_detail_2` | `q_concern_detail_3` |
| **Text** | "What specifically concerns you about your **{area_1}**?" | Same pattern for `{area_2}` | Same pattern for `{area_3}` |
| **Why it exists** | A raw area name ("Jaw") is too vague for the LLM to act on; "weak definition" vs. "asymmetry" produces materially different, specific report language | Same | Same |
| **Input Type** | Checkbox (dynamic option set per area — see sub-table below) | Same | Same |
| **Required** | Req if area selected | Req if `q_concern_areas` has ≥2 selections | Req if `q_concern_areas` has exactly 3 selections |
| **Validation** | Options from the area-specific set | Same | Same |
| **Default** | None | None | None |
| **DB field** | `q_concern_detail_1` | `q_concern_detail_2` | `q_concern_detail_3` |
| **Used in AI Prompt** | Yes | Yes | Yes |
| **Used in Report** | Yes | Yes | Yes |
| **Related Sections** | Whichever area was selected | Same | Same |

**Dynamic option sets by area** (only the relevant subset is shown, based on which area occupies that slot):

| Area | Option set |
|---|---|
| Hair | Thinning at crown / Receding hairline / Overall low density / Texture/frizz |
| Brows | Sparse / Asymmetrical / Shape not flattering |
| Eyes | Under-eye circles/puffiness / Hooding / Asymmetry / Spacing |
| Nose | Size / Bridge shape / Tip shape / Symmetry |
| Cheeks | Volume loss / Asymmetry / Prominence |
| Jaw | Weak definition / Asymmetry / Width |
| Lips | Volume / Symmetry / Shape |
| Chin | Recession / Prominence / Asymmetry |
| Skin | *(routed to the dedicated Skin section instead — not duplicated here)* |
| Neck | Sagging / Definition |
| Ears | Prominence / Asymmetry |

> **Design note:** "Skin" is intentionally excluded from this dynamic set because Section 4 already gathers deep, structured skin detail. If a user selects Skin as a top-3 concern, that selection is used purely as a **prioritization flag** (moves Skin to the top of the report), not a trigger for a redundant question.

### Section 4 — Skin

| Field | Q10 | Q11 | Q12 | Q13 | Q14 | Q15 | Q16 |
|---|---|---|---|---|---|---|---|
| **ID** | `q_skin_type` | `q_acne` | `q_acne_severity` | `q_aging_signs` | `q_aging_signs_detail` | `q_skincare_routine` | `q_sunscreen_daily` |
| **Text** | "How would you describe your skin type?" | "Do you experience acne or breakouts?" | "How would you describe it?" | "Do you have visible signs of aging that concern you?" | "Which ones?" | "Do you currently follow a skincare routine?" | "Do you wear sunscreen daily?" |
| **Why it exists** | Base classifier for every skin recommendation (oily-skin advice ≠ dry-skin advice) | Gate for acne-specific analysis — asking severity of non-existent acne wastes a question and confuses the LLM prompt | Only relevant if acne = Yes; severity changes recommendation intensity | Gate for aging-specific analysis | Only relevant if aging signs = Yes; specifics drive which aging language appears | Avoids recommending "start a routine" to someone who already has one — recommend *refinement* instead | Direct, well-evidenced aging/damage risk factor; also lets the report avoid over-recommending sunscreen to someone who already uses it |
| **Input Type** | Radio | Radio (Y/N) | Radio | Radio (Y/N) | Checkbox | Radio (Y/N) | Radio (Y/N) |
| **Required** | Req | Req | Req if Q11=Yes | Req | Req if Q13=Yes | Req | Req |
| **Options** | Oily / Dry / Combination / Normal / Not sure | Yes / No | Mild / Moderate / Severe | Yes / No | Fine lines / Sagging / Volume loss / Dullness / Uneven tone | Yes / No | Yes / No |
| **Default** | "Not sure" | — | — | — | — | — | — |
| **DB field** | `q_skin_type` | `q_acne` | `q_acne_severity` | `q_aging_signs` | `q_aging_signs_detail` (array) | `q_skincare_routine` | `q_sunscreen_daily` |
| **Used in AI Prompt** | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| **Used in Report** | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| **Related Sections** | Skin | Skin | Skin | Skin, Neck (aging) | Skin, Neck | Skin (recommendation framing) | Skin (risk-factor framing) |

**Branch:** `q_acne = No` → skip `q_acne_severity`, proceed to `q_aging_signs`.
**Branch:** `q_aging_signs = No` → skip `q_aging_signs_detail`, proceed to `q_skincare_routine`.

### Section 5 — Hair

| Field | Q17 | Q18 | Q19 |
|---|---|---|---|
| **ID** | `q_hair_concern` | `q_hair_concern_detail` | `q_facial_hair` |
| **Text** | "Do you have concerns about hair thinning, loss, or your hairline?" | "Which best describes it?" | "Do you have facial hair (beard/mustache) that we should factor into the jaw and chin analysis?" |
| **Why it exists** | Gate — avoids a hair-loss-specific prompt for someone with no such concern | Specific enough for the LLM to speak to crown vs. hairline vs. overall density, which read very differently in a report | Facial hair visually obscures jaw/chin landmarks; the CV layer and report language both need to know whether "weak jawline" is a measurement or a beard-coverage artifact |
| **Input Type** | Radio (Y/N) | Checkbox | Radio (Y/N) |
| **Required** | Req | Req if Q17=Yes | Conditional (see branch) |
| **Options** | Yes / No | Thinning at crown / Receding hairline / Overall low density / Not sure | Yes / No |
| **DB field** | `q_hair_concern` | `q_hair_concern_detail` | `q_facial_hair` |
| **Used in AI Prompt** | Yes | Yes | Yes |
| **Used in Report** | Yes | Yes | Yes |
| **Related Sections** | Hair | Hair | Jaw, Chin |

**Branch:** `q_hair_concern = No` → skip `q_hair_concern_detail`.
**Branch (inclusivity-aware):** `q_facial_hair` is skipped **only** when `q_gender = Female`. It is shown for Male, Non-binary, and Prefer-not-to-say, since facial hair is not exclusive to one gender identity and skipping it for anyone but an explicit "Female" answer avoids incorrectly assuming who can/can't have a beard.

### Section 6 — Lifestyle

| Field | Q20 | Q21 |
|---|---|---|
| **ID** | `q_lifestyle_habits` | `q_sleep_quality` |
| **Text** | "Do any of these apply to you?" | "How would you describe your typical sleep?" |
| **Why it exists** | Smoking and sun exposure are the two most evidence-backed accelerants of visible skin aging — this is the confirmed example field from `API_SPEC.md` §8.2 | Poor sleep visibly affects under-eye appearance and skin dullness; distinct enough from the habits checklist to warrant its own scaled question |
| **Input Type** | Checkbox (multi) | Radio |
| **Required** | Req (can select "None of these") | Req |
| **Options** | Smoker / High sun exposure / High stress / Low water intake / None of these | Good (7–9 hrs, restful) / Inconsistent / Poor (short or restless) |
| **DB field** | `q_lifestyle_habits` (array) | `q_sleep_quality` |
| **Used in AI Prompt** | Yes | Yes |
| **Used in Report** | Yes | Yes |
| **Related Sections** | Skin, Eyes (aging risk framing) | Eyes, Skin |

### Section 7 — History & Additional Context

| Field | Q22 | Q23 |
|---|---|---|
| **ID** | `q_previous_procedures` | `q_additional_context` |
| **Text** | "Have you had any cosmetic treatments or procedures before?" | "Anything else you'd like the analysis to take into account? *(optional)*" |
| **Why it exists** | Prevents the LLM from recommending something the user has already done (e.g. suggesting filler to someone who already has it) | A bounded free-text escape hatch — catches genuinely relevant context (e.g. "I just recovered from surgery") that no structured question anticipated, without turning the whole questionnaire into free text |
| **Input Type** | Checkbox | Text (long) |
| **Required** | Req (can select "None") | **Opt** |
| **Options** | Botox/Filler / Skincare procedures (peels, laser) / Surgical / Orthodontic/dental / None | Free text, max 300 characters |
| **DB field** | `q_previous_procedures` (array) | `q_additional_context` |
| **Used in AI Prompt** | Yes | Yes (appended as raw context, sanitized — see §6 security note) |
| **Used in Report** | Yes | Only if directly relevant; not guaranteed verbatim inclusion |
| **Related Sections** | Recommendations (all areas) | Any |

---

## 4. Branching Flow Diagram

```
q_gender ─┬─(Female)──────────────────────────► q_age_range
          └─(Male / Non-binary / Prefer n/a)──► q_age_range
                                                     │
q_age_range ────────────────────────────────────────► q_ethnicity (optional)
                                                     │
q_ethnicity ─────────────────────────────────────────► q_goal
                                                     │
q_goal ──────────────────────────────────────────────► q_concern_areas (select up to 3)
                                                     │
        ┌────────────────────────────────────────────┴───────────────────────────────┐
        │ 1 area selected           │ 2 areas selected              │ 3 areas selected │
        ▼                           ▼                                ▼
q_concern_detail_1 ──► q_procedure_openness
q_concern_detail_1 ──► q_concern_detail_2 ──► q_procedure_openness
q_concern_detail_1 ──► q_concern_detail_2 ──► q_concern_detail_3 ──► q_procedure_openness
                                                     │
q_procedure_openness ────────────────────────────────► q_skin_type
                                                     │
q_skin_type ──────────────────────────────────────────► q_acne
                                                     │
q_acne ─┬─(Yes)──► q_acne_severity ──► q_aging_signs
        └─(No)───────────────────────► q_aging_signs
                                                     │
q_aging_signs ─┬─(Yes)──► q_aging_signs_detail ──► q_skincare_routine
               └─(No)────────────────────────────► q_skincare_routine
                                                     │
q_skincare_routine ───────────────────────────────────► q_sunscreen_daily
                                                     │
q_sunscreen_daily ─────────────────────────────────────► q_hair_concern
                                                     │
q_hair_concern ─┬─(Yes)──► q_hair_concern_detail ──► [facial_hair gate]
                └─(No)─────────────────────────────► [facial_hair gate]
                                                     │
[facial_hair gate] ─┬─(gender = Female)──────────────► q_lifestyle_habits  (q_facial_hair SKIPPED)
                    └─(gender ≠ Female)───────────────► q_facial_hair ──► q_lifestyle_habits
                                                     │
q_lifestyle_habits ────────────────────────────────────► q_sleep_quality
                                                     │
q_sleep_quality ────────────────────────────────────────► q_previous_procedures
                                                     │
q_previous_procedures ─────────────────────────────────► q_additional_context ──► [SUBMIT]
```

**Branch rationale summary:**

| Branch | Condition | Effect | Why |
|---|---|---|---|
| Concern deep-dive count | `count(q_concern_areas)` | Shows 1, 2, or 3 deep-dive questions | Never ask about an area the user didn't flag as top-3 |
| Acne detail | `q_acne = No` | Skip `q_acne_severity` | Severity is meaningless without the condition |
| Aging detail | `q_aging_signs = No` | Skip `q_aging_signs_detail` | Same pattern |
| Hair detail | `q_hair_concern = No` | Skip `q_hair_concern_detail` | Same pattern |
| Facial hair | `q_gender = Female` | Skip `q_facial_hair` | Statistically near-always irrelevant for this group, while still shown to Male/Non-binary/Prefer-not-to-say rather than assumed |
| Procedure openness | `q_procedure_openness = "Natural / non-invasive only"` | Does **not** skip any question — instead sets a prompt-level flag: *"Do not recommend surgical or injectable procedures; frame all recommendations as skincare, grooming, or non-invasive"* | This is a content-shaping branch, not a skip branch — Requirement #6's example ("avoid cosmetic procedures") is implemented here |

---

## 5. AI Prompt Mapping Table

Per `ARCHITECTURE.md` §6, the Prompt Builder assembles **CV measurements + questionnaire context** into one structured prompt. Below is how each question becomes a prompt fragment (illustrative phrasing — actual prompt templates live in `backend/app/modules/analysis/ai/prompt_builder.py`):

| Question | Prompt fragment logic |
|---|---|
| `q_gender` | "The user identifies as {gender}." — informs tone and beard-related jaw framing |
| `q_age_range` | "The user is in the {age_range} age range." — calibrates aging-language intensity |
| `q_ethnicity` | If present: "Calibrate proportion assessments using {ethnicity} facial norms where relevant." |
| `q_goal` | "The user's primary motivation is: {goal}." — sets narrative tone (clinical vs. casual vs. exploratory) |
| `q_concern_areas` | "The user's top concerns, in priority order, are: {area_1}, {area_2}, {area_3}. Present these sections first and in greater depth." |
| `q_concern_detail_*` | "Regarding {area}, the user specifically flagged: {selected options}. Address these directly in the {area} section." |
| `q_procedure_openness` | If "Natural only": "Do not recommend surgical or injectable procedures. Frame all recommendations as skincare, grooming, or non-invasive lifestyle changes." If "Any": "All recommendation types, including surgical/cosmetic, are in scope." |
| `q_skin_type` | "The user's self-reported skin type is {type}. Tailor skin recommendations accordingly." |
| `q_acne` / `q_acne_severity` | "The user reports {severity} acne. Include acne-specific guidance in the Skin section." |
| `q_aging_signs` / `q_aging_signs_detail` | "The user is concerned about: {list}. Address these specifically in Skin/Neck sections." |
| `q_skincare_routine` | "The user {does/does not} currently follow a skincare routine — recommend {refinements to existing routine / a foundational routine}." |
| `q_sunscreen_daily` | "The user {does/does not} wear daily sunscreen — {reinforce/prioritize} this in recommendations." |
| `q_hair_concern` / `q_hair_concern_detail` | "The user is concerned about {hair issue}. Address this in the Hair section." |
| `q_facial_hair` | "The user has facial hair. When assessing jaw/chin definition, note that facial hair may affect visual measurement and account for this in the interpretation." |
| `q_lifestyle_habits` | "The user's lifestyle factors include: {list}. Factor these into aging/skin-risk framing." |
| `q_sleep_quality` | "The user reports {sleep quality} sleep — factor into under-eye and skin-dullness commentary." |
| `q_previous_procedures` | "The user has previously had: {list}. Do not recommend treatments they've already had; consider maintenance framing instead." |
| `q_additional_context` | Appended verbatim (sanitized, length-capped) as: "Additional user-provided context: {text}." |

Per `TESTING_PLAN.md` §5.3, the prompt **always** includes a slot for all 11 feature areas regardless of which were flagged as top concerns — concern flags only affect ordering/depth, never omission.

---

## 6. Database Mapping Table

Per `DATABASE.md` §5.2, all answers persist as a single JSONB object on `questionnaire_responses.responses`, keyed by question ID:

```json
{
  "q_gender": "Male",
  "q_age_range": "25-34",
  "q_ethnicity": "Prefer not to say",
  "q_goal": "Skincare & grooming improvement",
  "q_concern_areas": ["Jaw", "Skin", "Hair"],
  "q_concern_detail_1": ["Weak definition"],
  "q_concern_detail_2": [],
  "q_procedure_openness": "Open to minor treatments (skincare, dermal)",
  "q_skin_type": "Combination",
  "q_acne": "No",
  "q_aging_signs": "Yes",
  "q_aging_signs_detail": ["Fine lines"],
  "q_skincare_routine": "Yes",
  "q_sunscreen_daily": "No",
  "q_hair_concern": "Yes",
  "q_hair_concern_detail": ["Receding hairline"],
  "q_facial_hair": "Yes",
  "q_lifestyle_habits": ["High sun exposure"],
  "q_sleep_quality": "Inconsistent",
  "q_previous_procedures": ["None"],
  "q_additional_context": ""
}
```

**Security/privacy note:** `q_additional_context` is free text and is the one field with injection/PII risk — it must be length-capped, stripped of executable content, and never interpolated into the prompt without sanitization, since it flows directly into an LLM call. `q_ethnicity` is sensitive-attribute data; store and transmit it under the same access-control rules as the rest of `questionnaire_responses` (ownership-scoped per `ARCHITECTURE.md` §9), and do not expose it in any aggregate/analytics view without an explicit decision to do so.

---

## 7. Report Mapping Table

| Report Section (of the 11 confirmed feature areas) | Questions feeding it |
|---|---|
| **Hair** | `q_hair_concern`, `q_hair_concern_detail`, `q_concern_areas`(if selected), `q_concern_detail_*` |
| **Brows** | `q_concern_areas`, `q_concern_detail_*` |
| **Eyes** | `q_concern_areas`, `q_concern_detail_*`, `q_sleep_quality`, `q_aging_signs_detail` |
| **Nose** | `q_concern_areas`, `q_concern_detail_*`, `q_ethnicity` |
| **Cheeks** | `q_concern_areas`, `q_concern_detail_*`, `q_ethnicity`, `q_aging_signs_detail` |
| **Jaw** | `q_concern_areas`, `q_concern_detail_*`, `q_facial_hair`, `q_ethnicity` |
| **Lips** | `q_concern_areas`, `q_concern_detail_*` |
| **Chin** | `q_concern_areas`, `q_concern_detail_*`, `q_facial_hair` |
| **Skin** | `q_skin_type`, `q_acne`, `q_acne_severity`, `q_aging_signs`, `q_aging_signs_detail`, `q_skincare_routine`, `q_sunscreen_daily`, `q_lifestyle_habits`, `q_age_range` |
| **Neck** | `q_aging_signs_detail`, `q_concern_areas`, `q_concern_detail_*` |
| **Ears** | `q_concern_areas`, `q_concern_detail_*` |
| **Recommendations (cross-cutting)** | `q_procedure_openness`, `q_previous_procedures`, `q_goal` |

---

## 8. Rejected Questions (and why)

Requirement #8 — questions considered and **excluded**:

| Rejected question | Why it doesn't make the cut |
|---|---|
| "Rate your attractiveness 1–10" | Pure vanity metric with no traceable business purpose; doesn't feed the CV pipeline, prompt, or any report section. Actively harmful for user wellbeing framing. |
| "What's your favorite celebrity's look?" | Aspirational-reference questions add no measurable prompt value here (no reference-image comparison feature is in Phase 1 scope) and invite scope creep toward Phase 2 image-generation features. |
| "How much do you weigh / what's your BMI?" | Not used by any of the 11 facial feature areas or the CV measurement pipeline; body weight is out of scope for a facial analysis product. |
| "What's your occupation?" | No documented report section or recommendation type depends on occupation; would be data collection without a traceable purpose. |
| "How did you hear about us?" | Legitimate marketing question, but it improves nothing about the AI analysis — belongs in analytics (Phase 2), not the personalization questionnaire. |
| "Email address" as a questionnaire question | Already collected during sign up/sign in (`ARCHITECTURE.md` §4.2a, confirmed account-based authentication) — duplicating it here would create two sources of truth for the same field. |
| Separate detail question for every one of the 11 areas (33 total, one per area) | Would blow past the confirmed 23-question budget and ask about areas the user never flagged as a concern — the conditional `q_concern_detail_1..3` design gets the same personalization value at a third of the question count. |

---

## 9. Comparison Against Qoves Onboarding

Based on the client's shared Qoves reference material (`CLIENT_DISCUSSION_QA`):

| Aspect | Qoves | This design | Note |
|---|---|---|---|
| Personalization via questionnaire feeding analysis | Yes | Yes | Confirmed as the explicit target to match (`CLIENT_DISCUSSION_QA`: "closer match to how Qoves actually personalises results") |
| Human expert review before final report | Yes | **No** — fully AI-generated | Explicitly out of scope; the client and vendor discussed this directly and confirmed the AI must generate the report without a human-in-the-loop step |
| Photo validation guidance | Yes | Yes | Matches "guidelines screen" per `CLIENT_DISCUSSION_QA` |
| Branching questionnaire | Implied by personalization depth | Yes, explicit branch tree (§4) | This design makes the branching logic fully explicit and testable, which is not visible from the Qoves reference alone |
| Fixed question count | Unknown (not confirmed by any source) | 23, matching the client-confirmed scope | Improvement: a documented, versioned, testable question set vs. an opaque reference |
| Procedure-openness filtering | Not evidenced in the shared material | Yes (`q_procedure_openness`) | Improvement: directly addresses Requirement #6's stated example of steering recommendations away from cosmetic procedures when the user wants natural options only |

---

## 10. UX Recommendations

- **Progress indicator**: show "Section X of 7" rather than "Question N of 23" — section-based framing reads as shorter and reduces drop-off, while the underlying config still enforces all 23/conditional questions.
- **Save-and-resume**: already required by `ARCHITECTURE.md` §10 and `API_SPEC.md` §8.3 — surface this explicitly in the UI (e.g., "Your progress is saved automatically") so users don't fear losing answers.
- **Conditional questions should animate in**, not reload the page, so skipped questions feel like a natural branch rather than a broken flow.
- **`q_ethnicity` and `q_gender` should visibly state their purpose** inline (a one-line "why we ask" tooltip) given their sensitivity — this reduces both drop-off and mistrust.
- **`q_additional_context` should have a visible character counter** (max 300) so users don't type a paragraph that gets silently truncated.
- **Cap total time-to-complete** — with ~19–23 effective questions (branch-dependent) and mostly single-tap inputs, target under 3 minutes; avoid this becoming the "Phase 2 admin-editable question set" the docs explicitly deferred (`DATABASE.md` §5.2 Notes).

---

## 11. Future Phase 2 Questions (explicitly out of MVP scope)

These would only make sense once Phase 2 features (hairstyle/outfit/aging generation, chat assistant, admin panel — per `PROJECT_OVERVIEW.md` §3 and `CLIENT_DISCUSSION_QA`) are built:

| Future question | Depends on |
|---|---|
| "Which hairstyles are you interested in seeing on yourself?" | Phase 2 AI hairstyle generation |
| "What's your typical clothing style?" | Phase 2 AI outfit recommendation |
| "Would you like to see how you might look in 10/20 years?" (opt-in) | Phase 2 aging simulation |
| "Do you have any follow-up questions about your results?" (free text → chat) | Phase 2 AI chat assistant |
| Admin-side "internal reviewer notes" field | Phase 2 admin review panel |

None of these belong in the MVP questionnaire — including them now would violate the confirmed Phase 1/Phase 2 scope boundary in `PROJECT_OVERVIEW.md` §3.

---

## 12. Final Recommendation — MVP Questionnaire (23 Questions)

The specification in §3 above **is** the final recommendation: 23 defined questions, 19 always shown to every user plus up to 4 conditional questions depending on branch paths (`q_concern_detail_2`, `q_concern_detail_3`, `q_acne_severity`, `q_aging_signs_detail`, `q_hair_concern_detail`, `q_facial_hair` — some mutually exclusive with each other), organized into 7 sections, fully traceable to the 11 report feature areas and the prompt-personalization goals in `ARCHITECTURE.md` §6.

**Before implementation, two things need explicit client/product sign-off, since they're genuinely undecided rather than assumed:**

1. **Under-18 handling** for `q_age_range` — no consent/guardian flow exists in the current scope; this needs a decision (block, require guardian consent, or exclude the option entirely) before `q_age_range` ships as specified.
2. **`q_ethnicity` inclusion** — it improves proportion-calibration accuracy, but collecting a sensitive attribute — even now that it's tied to a real authenticated account rather than a guest session (`ARCHITECTURE.md` §4.2a) — warrants an explicit privacy-review checkpoint before launch, not just an engineering decision.

Everything else in this document is implementation-ready and can be encoded directly as the versioned `backend/app/modules/questionnaire/config.py` / `questionnaire_v1.json` referenced in `TASKS.md` TASK-6.1.
