// Questionnaire API service (TASK-6.8), typed against API_SPEC.md §8.1-8.3.
import { apiClient } from "./apiClient";

/** One `show_if` predicate (backend `config.py`'s `BranchCondition`); a question's
 * `show_if` list is AND-combined — see questionnaireBranching.ts. */
export interface BranchCondition {
  kind: "equals" | "not_equals" | "concern_detail_slot";
  question?: string;
  value?: string;
  slot_index?: number;
}

export interface QuestionDefinition {
  id: string;
  type: "single_select" | "multi_select" | "text";
  text: string;
  options: string[];
  next: Record<string, string>;
  section: string;
  required: boolean;
  show_if?: BranchCondition[] | null;
  max_selections?: number | null;
  max_length?: number | null;
  /** Dynamic per-area option set, present only on q_concern_detail_1..3. */
  options_by_area?: Record<string, string[]> | null;
  /** Which of q_concern_areas' selections (0-based) fills this slot. */
  area_slot_index?: number | null;
}

export interface QuestionnaireDefinition {
  version: string;
  questions: QuestionDefinition[];
}

/** A single question's answer: one option (`single_select`) or several (`multi_select`). */
export type QuestionnaireAnswer = string | string[];

export interface QuestionnaireResponseCreated {
  id: string;
  completed_at: string | null;
  created_at: string;
}

export interface QuestionnaireResponseDetail {
  id: string;
  responses: Record<string, QuestionnaireAnswer>;
  completed_at: string | null;
  created_at: string;
}

export const questionnaireService = {
  /** `GET /api/v1/questionnaire` (§8.1) — the versioned definition, no auth required. */
  getDefinition(): Promise<QuestionnaireDefinition> {
    return apiClient.get<QuestionnaireDefinition>("/api/v1/questionnaire");
  },

  /** `POST /api/v1/questionnaire/responses` (§8.2) — always creates a new response set. */
  submitResponse(
    responses: Record<string, QuestionnaireAnswer>,
    completed: boolean,
  ): Promise<QuestionnaireResponseCreated> {
    return apiClient.post<QuestionnaireResponseCreated>("/api/v1/questionnaire/responses", {
      responses,
      completed,
    });
  },

  /** `GET /api/v1/questionnaire/responses/{id}` (§8.3) — ownership-scoped. */
  getResponse(id: string): Promise<QuestionnaireResponseDetail> {
    return apiClient.get<QuestionnaireResponseDetail>(`/api/v1/questionnaire/responses/${id}`);
  },
};
