"""Branching questionnaire definition (TASK-6.1), per `docs/ONBOARDING_QUESTIONNAIRE_SPEC.md`.

The question set/branching rules are versioned **application configuration**,
not a database-driven entity — `DATABASE.md` §5.2 Notes is explicit that only
*answers* are persisted, never the question structure itself. This module is
the single source of truth `GET /api/v1/questionnaire` (TASK-6.2) serves and
the branch-validation service (TASK-6.5) walks.

## Branching model

The 24-question flow (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §3/§4, plus the
client-directed required `q_name` lead-in) is fundamentally a **fixed
sequence** with a few conditional skips — unlike the
single confirmed `API_SPEC.md` §8.1 example (`q_skin_concerns` branching to a
different next question per selected option), none of these questions
need per-answer branching. So `next` is always `{"default": <next id>}` (or
`{}` for the terminal question), auto-derived from `QUESTIONS`' order, and
the real conditional logic lives in `show_if`:

- `show_if` is a list of conditions (all must hold — AND) evaluated against
  the full `responses` dict so far. A question whose `show_if` fails is
  skipped entirely: not required, and the walker moves straight to its
  `next` without needing an answer for it. Three kinds are needed:
    - `equals` / `not_equals` — compare another (always-earlier, so already
      answered by the time this is checked) question's answer.
    - `concern_detail_slot` — special-cased for `q_concern_detail_1..3`:
      shown only if `q_concern_areas` has at least `slot_index + 1`
      selections *and* the area at that slot isn't "Skin" (per the spec's
      design note: Skin already has its own dedicated section, so selecting
      it as a top-3 concern is a prioritization flag only, never a trigger
      for a redundant detail question).
- A question with no `show_if` is always shown. Whether it's *required* once
  shown is the separate, static `required` field — this collapses every
  "Req if <condition>" row in the spec into `show_if` (gates visibility) +
  `required: True` (mandatory whenever visible), except `q_ethnicity` and
  `q_additional_context`, which are always visible but genuinely optional.

`q_concern_detail_1..3` additionally carry `options_by_area` (the dynamic
option set for whichever concern area occupies that slot) and
`area_slot_index` (which of `q_concern_areas`' selections, in submitted
order, fills this slot) — both `options` and `text`'s `{area}` placeholder
must be resolved by the caller (frontend for display, backend for
validation) once `q_concern_areas` is known; they can't be resolved at
config-definition time since no answers exist yet when `GET
/api/v1/questionnaire` is served.

## Two items the spec flags as pending sign-off, not implementation gaps

Per `ONBOARDING_QUESTIONNAIRE_SPEC.md` §12, these are implemented exactly as
specified (the mechanism/options are implementation-ready), but are flagged
here per that document's own instruction, mirroring how other open items are
carried forward elsewhere in this codebase rather than silently resolved:

1. **`q_age_range`'s "Under 18" option** — no guardian-consent/age-gate flow
   exists anywhere in this codebase (none is defined by any source
   document); selecting it is accepted like any other option today. Needs a
   client/product decision before launch.
2. **`q_ethnicity`** — collecting a sensitive attribute in a guest-compatible
   (unauthenticated) flow warrants a privacy-review checkpoint before
   launch, per the spec. Implemented as optional, defaulting client-side to
   "Prefer not to say".
"""

from typing import Literal, TypedDict

QUESTIONNAIRE_VERSION = "2.1"

SECTION_ORDER: list[str] = [
    "About You",
    "Your Goals",
    "Concern Deep-Dive",
    "Skin",
    "Hair",
    "Lifestyle",
    "History & Additional Context",
]

# The 11 confirmed feature areas (`TESTING_PLAN.md` §5.3) — the full set
# `q_concern_areas` offers, and report sections that must always be covered
# regardless of which (if any) get flagged as a top-3 concern here.
FEATURE_AREAS: list[str] = [
    "Hair",
    "Brows",
    "Eyes",
    "Nose",
    "Cheeks",
    "Jaw",
    "Lips",
    "Chin",
    "Skin",
    "Neck",
    "Ears",
]

# Per-area option sets for the concern-deep-dive slots (§3 Section 3
# sub-table). "Skin" is deliberately absent — see the module docstring.
CONCERN_DETAIL_OPTIONS_BY_AREA: dict[str, list[str]] = {
    "Hair": ["Thinning at crown", "Receding hairline", "Overall low density", "Texture/frizz"],
    "Brows": ["Sparse", "Asymmetrical", "Shape not flattering"],
    "Eyes": ["Under-eye circles/puffiness", "Hooding", "Asymmetry", "Spacing"],
    "Nose": ["Size", "Bridge shape", "Tip shape", "Symmetry"],
    "Cheeks": ["Volume loss", "Asymmetry", "Prominence"],
    "Jaw": ["Weak definition", "Asymmetry", "Width"],
    "Lips": ["Volume", "Symmetry", "Shape"],
    "Chin": ["Recession", "Prominence", "Asymmetry"],
    "Neck": ["Sagging", "Definition"],
    "Ears": ["Prominence", "Asymmetry"],
}


class BranchCondition(TypedDict, total=False):
    """A single `show_if` predicate; a question's `show_if` list is AND-combined."""

    kind: Literal["equals", "not_equals", "concern_detail_slot"]
    question: str  # unused for "concern_detail_slot" (always keyed to q_concern_areas)
    value: str  # unused for "concern_detail_slot"
    slot_index: int  # only for "concern_detail_slot"


class _QuestionBase(TypedDict):
    id: str
    type: Literal["single_select", "multi_select", "text"]
    text: str
    options: list[str]
    next: dict[str, str]
    section: str
    required: bool


class QuestionDefinition(_QuestionBase, total=False):
    show_if: list[BranchCondition]
    max_selections: int
    max_length: int
    options_by_area: dict[str, list[str]]
    area_slot_index: int


class QuestionnaireDefinition(TypedDict):
    version: str
    questions: list[QuestionDefinition]


class QuestionnaireConfigError(ValueError):
    """The questionnaire definition itself is malformed (dangling branch, etc.)."""


def _concern_detail_question(slot_index: int, next_id: str) -> QuestionDefinition:
    """Build one of `q_concern_detail_1..3` (§3 Section 3) — identical shape
    apart from which slot (0/1/2) of `q_concern_areas`' selections it covers.
    """
    return {
        "id": f"q_concern_detail_{slot_index + 1}",
        "type": "multi_select",
        "text": "What specifically concerns you about your {area}?",
        "options": [],
        "next": {"default": next_id},
        "section": "Concern Deep-Dive",
        "required": True,
        "show_if": [{"kind": "concern_detail_slot", "slot_index": slot_index}],
        "options_by_area": CONCERN_DETAIL_OPTIONS_BY_AREA,
        "area_slot_index": slot_index,
    }


def _build_questions() -> list[QuestionDefinition]:
    # Declared in walk order (`ONBOARDING_QUESTIONNAIRE_SPEC.md` §4 diagram);
    # `next` is filled in afterward from this order, so it can't drift from
    # the declaration below.
    questions: list[QuestionDefinition] = [
        {
            "id": "q_name",
            "type": "text",
            "text": "What name should we use on your report?",
            "options": [],
            "next": {},
            "section": "About You",
            "required": True,
            "max_length": 80,
        },
        {
            "id": "q_gender",
            "type": "single_select",
            "text": "How do you identify?",
            "options": ["Male", "Female", "Non-binary", "Prefer not to say"],
            "next": {},
            "section": "About You",
            "required": True,
        },
        {
            "id": "q_age_range",
            "type": "single_select",
            "text": "What's your age range?",
            "options": ["Under 18", "18-24", "25-34", "35-44", "45-54", "55+"],
            "next": {},
            "section": "About You",
            "required": True,
        },
        {
            "id": "q_ethnicity",
            "type": "single_select",
            "text": (
                "What best describes your ethnic background? (optional — helps us "
                "calibrate facial-proportion norms accurately for you)"
            ),
            "options": [
                "East Asian",
                "South Asian",
                "Black",
                "White",
                "Hispanic/Latino",
                "Middle Eastern",
                "Mixed",
                "Other",
                "Prefer not to say",
            ],
            "next": {},
            "section": "About You",
            "required": False,
        },
        {
            "id": "q_goal",
            "type": "single_select",
            "text": "What brings you here today?",
            "options": [
                "General curiosity",
                "Preparing for a specific event",
                "Considering cosmetic treatment",
                "Skincare & grooming improvement",
            ],
            "next": {},
            "section": "Your Goals",
            "required": True,
        },
        {
            "id": "q_concern_areas",
            "type": "multi_select",
            "text": "Which areas concern you most? (choose up to 3)",
            "options": list(FEATURE_AREAS),
            "next": {},
            "section": "Your Goals",
            "required": True,
            "max_selections": 3,
        },
        _concern_detail_question(0, "q_concern_detail_2"),
        _concern_detail_question(1, "q_concern_detail_3"),
        _concern_detail_question(2, "q_procedure_openness"),
        {
            "id": "q_procedure_openness",
            "type": "single_select",
            "text": "How open are you to different types of improvements?",
            "options": [
                "Natural / non-invasive only",
                "Open to minor treatments (skincare, dermal)",
                "Open to any options including surgical",
            ],
            "next": {},
            "section": "Your Goals",
            "required": True,
        },
        {
            "id": "q_skin_type",
            "type": "single_select",
            "text": "How would you describe your skin type?",
            "options": ["Oily", "Dry", "Combination", "Normal", "Not sure"],
            "next": {},
            "section": "Skin",
            "required": True,
        },
        {
            "id": "q_acne",
            "type": "single_select",
            "text": "Do you experience acne or breakouts?",
            "options": ["Yes", "No"],
            "next": {},
            "section": "Skin",
            "required": True,
        },
        {
            "id": "q_acne_severity",
            "type": "single_select",
            "text": "How would you describe it?",
            "options": ["Mild", "Moderate", "Severe"],
            "next": {},
            "section": "Skin",
            "required": True,
            "show_if": [{"kind": "equals", "question": "q_acne", "value": "Yes"}],
        },
        {
            "id": "q_aging_signs",
            "type": "single_select",
            "text": "Do you have visible signs of aging that concern you?",
            "options": ["Yes", "No"],
            "next": {},
            "section": "Skin",
            "required": True,
        },
        {
            "id": "q_aging_signs_detail",
            "type": "multi_select",
            "text": "Which ones?",
            "options": ["Fine lines", "Sagging", "Volume loss", "Dullness", "Uneven tone"],
            "next": {},
            "section": "Skin",
            "required": True,
            "show_if": [{"kind": "equals", "question": "q_aging_signs", "value": "Yes"}],
        },
        {
            "id": "q_skincare_routine",
            "type": "single_select",
            "text": "Do you currently follow a skincare routine?",
            "options": ["Yes", "No"],
            "next": {},
            "section": "Skin",
            "required": True,
        },
        {
            "id": "q_sunscreen_daily",
            "type": "single_select",
            "text": "Do you wear sunscreen daily?",
            "options": ["Yes", "No"],
            "next": {},
            "section": "Skin",
            "required": True,
        },
        {
            "id": "q_hair_concern",
            "type": "single_select",
            "text": "Do you have concerns about hair thinning, loss, or your hairline?",
            "options": ["Yes", "No"],
            "next": {},
            "section": "Hair",
            "required": True,
        },
        {
            "id": "q_hair_concern_detail",
            "type": "multi_select",
            "text": "Which best describes it?",
            "options": [
                "Thinning at crown",
                "Receding hairline",
                "Overall low density",
                "Not sure",
            ],
            "next": {},
            "section": "Hair",
            "required": True,
            "show_if": [{"kind": "equals", "question": "q_hair_concern", "value": "Yes"}],
        },
        {
            "id": "q_facial_hair",
            "type": "single_select",
            "text": (
                "Do you have facial hair (beard/mustache) that we should factor into "
                "the jaw and chin analysis?"
            ),
            "options": ["Yes", "No"],
            "next": {},
            "section": "Hair",
            "required": True,
            # Shown for Male, Non-binary, and Prefer-not-to-say — skipped
            # only on an explicit "Female" answer (`ONBOARDING_QUESTIONNAIRE_SPEC.md`
            # §3 Section 5 branch note), not assumed for anyone else.
            "show_if": [{"kind": "not_equals", "question": "q_gender", "value": "Female"}],
        },
        {
            "id": "q_lifestyle_habits",
            "type": "multi_select",
            "text": "Do any of these apply to you?",
            "options": [
                "Smoker",
                "High sun exposure",
                "High stress",
                "Low water intake",
                "None of these",
            ],
            "next": {},
            "section": "Lifestyle",
            "required": True,
        },
        {
            "id": "q_sleep_quality",
            "type": "single_select",
            "text": "How would you describe your typical sleep?",
            "options": [
                "Good (7-9 hrs, restful)",
                "Inconsistent",
                "Poor (short or restless)",
            ],
            "next": {},
            "section": "Lifestyle",
            "required": True,
        },
        {
            "id": "q_previous_procedures",
            "type": "multi_select",
            "text": "Have you had any cosmetic treatments or procedures before?",
            "options": [
                "Botox/Filler",
                "Skincare procedures (peels, laser)",
                "Surgical",
                "Orthodontic/dental",
                "None",
            ],
            "next": {},
            "section": "History & Additional Context",
            "required": True,
        },
        {
            "id": "q_additional_context",
            "type": "text",
            "text": "Anything else you'd like the analysis to take into account? (optional)",
            "options": [],
            "next": {},
            "section": "History & Additional Context",
            "required": False,
            "max_length": 300,
        },
    ]

    for index, question in enumerate(questions):
        next_id = questions[index + 1]["id"] if index + 1 < len(questions) else None
        question["next"] = {"default": next_id} if next_id else {}

    return questions


_QUESTIONS: list[QuestionDefinition] = _build_questions()
_FIRST_QUESTION_ID = _QUESTIONS[0]["id"]


def _validate(questions: list[QuestionDefinition]) -> None:
    """Raise `QuestionnaireConfigError` for a malformed definition."""
    if not questions:
        raise QuestionnaireConfigError("Questionnaire definition has no questions.")

    ids = [question["id"] for question in questions]
    if len(ids) != len(set(ids)):
        raise QuestionnaireConfigError("Questionnaire definition has duplicate question ids.")

    known_ids = set(ids)
    for question in questions:
        for target in question["next"].values():
            if target not in known_ids:
                raise QuestionnaireConfigError(
                    f"Question '{question['id']}' has a dangling branch target: '{target}'."
                )
        for condition in question.get("show_if", []):
            referenced = condition.get("question")
            if referenced is not None and referenced not in known_ids:
                raise QuestionnaireConfigError(
                    f"Question '{question['id']}' has a show_if referencing "
                    f"unknown question '{referenced}'."
                )


_validate(_QUESTIONS)


def get_questionnaire_definition() -> QuestionnaireDefinition:
    """Return the current versioned questionnaire definition."""
    return {"version": QUESTIONNAIRE_VERSION, "questions": _QUESTIONS}


def get_questions_by_id() -> dict[str, QuestionDefinition]:
    """Return the definition's questions indexed by id, for branch-walking."""
    return {question["id"]: question for question in _QUESTIONS}


def get_first_question_id() -> str:
    """Return the id of the questionnaire's entry-point question."""
    return _FIRST_QUESTION_ID
