// Pure branching-logic helpers mirroring
// backend/app/modules/questionnaire/service.py's show_if evaluation and
// concern-area resolution, so the wizard's step-by-step UI always agrees
// with what the server will accept as complete. The server re-validates
// independently on submit — this mirror is for UX only, never trusted as
// the source of truth (see QuestionnaireForm.tsx's 422 handling).
import type { QuestionDefinition, QuestionnaireAnswer } from "./questionnaireService";

export function isAnswered(answer: QuestionnaireAnswer | undefined): boolean {
  if (answer === undefined) return false;
  if (Array.isArray(answer)) return answer.length > 0;
  // Required text (e.g. `q_name`) must be non-blank; optional text still
  // advances via `!required || isAnswered(...)` in QuestionnaireForm.
  if (typeof answer === "string") return answer.trim().length > 0;
  return true;
}

function resolveConcernArea(
  responses: Record<string, QuestionnaireAnswer>,
  slotIndex: number,
): string | null {
  const areas = responses.q_concern_areas;
  if (!Array.isArray(areas) || slotIndex >= areas.length) return null;
  return areas[slotIndex] ?? null;
}

/** Mirrors `service.py`'s `_is_shown` — a question with no `show_if` is always shown. */
export function isShown(
  question: QuestionDefinition,
  responses: Record<string, QuestionnaireAnswer>,
): boolean {
  const conditions = question.show_if;
  if (!conditions || conditions.length === 0) return true;

  return conditions.every((condition) => {
    switch (condition.kind) {
      case "equals":
        return condition.question ? responses[condition.question] === condition.value : false;
      case "not_equals":
        return condition.question ? responses[condition.question] !== condition.value : false;
      case "concern_detail_slot": {
        const area = resolveConcernArea(responses, condition.slot_index ?? 0);
        return area !== null && area !== "Skin";
      }
      default:
        return true;
    }
  });
}

/** Mirrors `service.py`'s `_effective_options` — dynamic per-area set for the
 * concern-detail slots, static `options` otherwise. */
export function effectiveOptions(
  question: QuestionDefinition,
  responses: Record<string, QuestionnaireAnswer>,
): string[] {
  if (!question.options_by_area) return question.options;
  const area = resolveConcernArea(responses, question.area_slot_index ?? 0);
  return area ? (question.options_by_area[area] ?? []) : [];
}

/** Resolves the `{area}` placeholder in a concern-detail question's text. */
export function effectiveText(
  question: QuestionDefinition,
  responses: Record<string, QuestionnaireAnswer>,
): string {
  if (question.area_slot_index === undefined || question.area_slot_index === null) {
    return question.text;
  }
  const area = resolveConcernArea(responses, question.area_slot_index);
  return area ? question.text.replace("{area}", area) : question.text;
}

/** Walks the fixed question sequence (`config.py`'s module docstring: no
 * real per-answer branching, only `show_if` skips) to find the next question
 * to display, skipping any whose `show_if` doesn't hold. */
export function findNextVisibleQuestion(
  questions: QuestionDefinition[],
  questionsById: Map<string, QuestionDefinition>,
  fromId: string,
  responses: Record<string, QuestionnaireAnswer>,
): QuestionDefinition | null {
  let current = questionsById.get(fromId)?.next.default;
  const visited = new Set<string>();

  while (current && !visited.has(current)) {
    visited.add(current);
    const question = questionsById.get(current);
    if (!question) return null;
    if (isShown(question, responses)) return question;
    current = question.next.default;
  }

  return null;
}

export function findFirstVisibleQuestion(
  questions: QuestionDefinition[],
  responses: Record<string, QuestionnaireAnswer>,
): QuestionDefinition | null {
  const first = questions[0];
  if (!first) return null;
  if (isShown(first, responses)) return first;

  const questionsById = new Map(questions.map((q) => [q.id, q]));
  return findNextVisibleQuestion(questions, questionsById, first.id, responses);
}
