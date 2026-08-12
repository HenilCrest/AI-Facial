// Unit tests for the client-side branching mirror (TASK-12.1 coverage
// consolidation).
//
// This module mirrors `backend/app/modules/questionnaire/service.py`'s
// `_is_shown`/`_effective_options` so the wizard never asks for an answer the
// server would reject as out-of-branch. It is UX-only — the server
// re-validates independently — but a divergence still strands the user mid
// questionnaire, so every predicate kind is exercised here.
import type { QuestionDefinition, QuestionnaireAnswer } from "../questionnaireService";
import {
  effectiveOptions,
  effectiveText,
  findFirstVisibleQuestion,
  findNextVisibleQuestion,
  isAnswered,
  isShown,
} from "../questionnaireBranching";

function question(overrides: Partial<QuestionDefinition> & { id: string }): QuestionDefinition {
  return {
    type: "single_select",
    text: "Question text",
    options: [],
    next: {},
    section: "s",
    required: true,
    ...overrides,
  };
}

describe("isAnswered", () => {
  it.each<[string, QuestionnaireAnswer | undefined, boolean]>([
    ["an unanswered question", undefined, false],
    ["a single-select answer", "Female", true],
    ["an empty string (blank text)", "", false],
    ["whitespace-only text", "   ", false],
    ["a non-blank text answer", "Alex", true],
    ["an empty multi-select", [], false],
    ["a populated multi-select", ["Eyes"], true],
  ])("treats %s as answered=%s", (_label, answer, expected) => {
    expect(isAnswered(answer)).toBe(expected);
  });
});

describe("isShown", () => {
  it("shows a question with no show_if conditions", () => {
    expect(isShown(question({ id: "q1" }), {})).toBe(true);
    expect(isShown(question({ id: "q1", show_if: [] }), {})).toBe(true);
    expect(isShown(question({ id: "q1", show_if: null }), {})).toBe(true);
  });

  it("evaluates an `equals` predicate against the referenced answer", () => {
    const q = question({
      id: "q_pregnancy",
      show_if: [{ kind: "equals", question: "q_gender", value: "Female" }],
    });

    expect(isShown(q, { q_gender: "Female" })).toBe(true);
    expect(isShown(q, { q_gender: "Male" })).toBe(false);
    expect(isShown(q, {})).toBe(false);
  });

  it("evaluates a `not_equals` predicate", () => {
    const q = question({
      id: "q_x",
      show_if: [{ kind: "not_equals", question: "q_gender", value: "Male" }],
    });

    expect(isShown(q, { q_gender: "Female" })).toBe(true);
    expect(isShown(q, { q_gender: "Male" })).toBe(false);
  });

  it("AND-combines multiple conditions", () => {
    const q = question({
      id: "q_x",
      show_if: [
        { kind: "equals", question: "q_gender", value: "Female" },
        { kind: "not_equals", question: "q_age", value: "Under 18" },
      ],
    });

    expect(isShown(q, { q_gender: "Female", q_age: "25-34" })).toBe(true);
    expect(isShown(q, { q_gender: "Female", q_age: "Under 18" })).toBe(false);
    expect(isShown(q, { q_gender: "Male", q_age: "25-34" })).toBe(false);
  });

  it("hides an equals/not_equals predicate that names no question", () => {
    // A malformed condition must fail closed, never accidentally show a
    // question the server would then reject as out-of-branch.
    expect(isShown(question({ id: "q", show_if: [{ kind: "equals", value: "x" }] }), {})).toBe(
      false,
    );
    expect(isShown(question({ id: "q", show_if: [{ kind: "not_equals", value: "x" }] }), {})).toBe(
      false,
    );
  });

  describe("concern_detail_slot", () => {
    const q = question({
      id: "q_concern_detail_1",
      show_if: [{ kind: "concern_detail_slot", slot_index: 0 }],
    });

    it("shows the slot when the matching concern area was selected", () => {
      expect(isShown(q, { q_concern_areas: ["Eyes", "Nose"] })).toBe(true);
    });

    it("hides the slot when that index was never filled", () => {
      expect(isShown(q, { q_concern_areas: [] })).toBe(false);
      expect(isShown(q, {})).toBe(false);
    });

    it("hides the slot for `Skin`, which has its own dedicated questions", () => {
      expect(isShown(q, { q_concern_areas: ["Skin"] })).toBe(false);
    });

    it("hides the slot when the concern answer is not a list at all", () => {
      expect(isShown(q, { q_concern_areas: "Eyes" })).toBe(false);
    });

    it("defaults to slot 0 when slot_index is omitted", () => {
      const noIndex = question({
        id: "q_concern_detail_1",
        show_if: [{ kind: "concern_detail_slot" }],
      });

      expect(isShown(noIndex, { q_concern_areas: ["Eyes"] })).toBe(true);
      expect(isShown(noIndex, { q_concern_areas: ["Skin"] })).toBe(false);
    });

    it("reads the second slot for slot_index 1", () => {
      const slot2 = question({
        id: "q_concern_detail_2",
        show_if: [{ kind: "concern_detail_slot", slot_index: 1 }],
      });

      expect(isShown(slot2, { q_concern_areas: ["Eyes", "Nose"] })).toBe(true);
      expect(isShown(slot2, { q_concern_areas: ["Eyes"] })).toBe(false);
    });
  });

  it("shows a question carrying an unrecognised predicate kind", () => {
    // Forward compatibility: a `show_if` kind added server-side that this
    // build does not know about should not silently hide the question.
    const q = question({
      id: "q",
      show_if: [{ kind: "future_kind" as unknown as "equals" }],
    });

    expect(isShown(q, {})).toBe(true);
  });
});

describe("effectiveOptions", () => {
  it("returns the static options when there is no per-area set", () => {
    const q = question({ id: "q", options: ["A", "B"] });

    expect(effectiveOptions(q, {})).toEqual(["A", "B"]);
  });

  it("returns the option set for the resolved concern area", () => {
    const q = question({
      id: "q_concern_detail_1",
      options: [],
      options_by_area: { Eyes: ["Dark circles", "Hooded lids"], Nose: ["Dorsal hump"] },
      area_slot_index: 0,
    });

    expect(effectiveOptions(q, { q_concern_areas: ["Eyes"] })).toEqual([
      "Dark circles",
      "Hooded lids",
    ]);
  });

  it("returns an empty set when no area fills the slot", () => {
    const q = question({
      id: "q_concern_detail_1",
      options: [],
      options_by_area: { Eyes: ["Dark circles"] },
      area_slot_index: 0,
    });

    expect(effectiveOptions(q, {})).toEqual([]);
  });

  it("returns an empty set when the resolved area has no configured options", () => {
    const q = question({
      id: "q_concern_detail_1",
      options: [],
      options_by_area: { Eyes: ["Dark circles"] },
      area_slot_index: 0,
    });

    expect(effectiveOptions(q, { q_concern_areas: ["Jaw"] })).toEqual([]);
  });

  it("defaults to slot 0 when area_slot_index is omitted", () => {
    const q = question({
      id: "q_concern_detail_1",
      options: [],
      options_by_area: { Eyes: ["Dark circles"] },
    });

    expect(effectiveOptions(q, { q_concern_areas: ["Eyes"] })).toEqual(["Dark circles"]);
  });
});

describe("effectiveText", () => {
  it("returns the text unchanged for a question with no area slot", () => {
    const q = question({ id: "q", text: "What is your age?" });

    expect(effectiveText(q, {})).toBe("What is your age?");
    expect(effectiveText(question({ id: "q", text: "T", area_slot_index: null }), {})).toBe("T");
  });

  it("substitutes the resolved area into the {area} placeholder", () => {
    const q = question({
      id: "q_concern_detail_1",
      text: "What concerns you about your {area}?",
      area_slot_index: 0,
    });

    expect(effectiveText(q, { q_concern_areas: ["Eyes"] })).toBe(
      "What concerns you about your Eyes?",
    );
  });

  it("leaves the placeholder intact when no area fills the slot", () => {
    const q = question({
      id: "q_concern_detail_1",
      text: "About your {area}?",
      area_slot_index: 0,
    });

    expect(effectiveText(q, {})).toBe("About your {area}?");
  });
});

describe("findNextVisibleQuestion", () => {
  const questions = [
    question({ id: "q1", next: { default: "q2" } }),
    question({
      id: "q2",
      next: { default: "q3" },
      show_if: [{ kind: "equals", question: "q_gender", value: "Female" }],
    }),
    question({ id: "q3", next: {} }),
  ];
  const byId = new Map(questions.map((q) => [q.id, q]));

  it("returns the immediate next question when it is shown", () => {
    expect(findNextVisibleQuestion(questions, byId, "q1", { q_gender: "Female" })?.id).toBe("q2");
  });

  it("skips over a hidden question to the next visible one", () => {
    expect(findNextVisibleQuestion(questions, byId, "q1", { q_gender: "Male" })?.id).toBe("q3");
  });

  it("returns null at the end of the sequence", () => {
    expect(findNextVisibleQuestion(questions, byId, "q3", {})).toBeNull();
  });

  it("returns null when `next.default` names a question that does not exist", () => {
    const dangling = [question({ id: "q1", next: { default: "missing" } })];
    expect(
      findNextVisibleQuestion(dangling, new Map(dangling.map((q) => [q.id, q])), "q1", {}),
    ).toBeNull();
  });

  it("terminates instead of looping forever on a cyclic `next` chain", () => {
    // Guards the `visited` set: a config bug that points two questions at
    // each other must not hang the wizard.
    const cyclic = [
      question({ id: "a", next: { default: "b" }, show_if: [{ kind: "equals", value: "x" }] }),
      question({ id: "b", next: { default: "a" }, show_if: [{ kind: "equals", value: "x" }] }),
    ];

    expect(
      findNextVisibleQuestion(cyclic, new Map(cyclic.map((q) => [q.id, q])), "a", {}),
    ).toBeNull();
  });
});

describe("findFirstVisibleQuestion", () => {
  it("returns null for an empty questionnaire", () => {
    expect(findFirstVisibleQuestion([], {})).toBeNull();
  });

  it("returns the first question when it is shown", () => {
    const questions = [question({ id: "q1", next: { default: "q2" } })];

    expect(findFirstVisibleQuestion(questions, {})?.id).toBe("q1");
  });

  it("walks forward when the first question is hidden", () => {
    const questions = [
      question({
        id: "q1",
        next: { default: "q2" },
        show_if: [{ kind: "equals", question: "q_gender", value: "Female" }],
      }),
      question({ id: "q2", next: {} }),
    ];

    expect(findFirstVisibleQuestion(questions, { q_gender: "Male" })?.id).toBe("q2");
  });
});
