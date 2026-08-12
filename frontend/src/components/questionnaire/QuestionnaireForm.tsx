// Questionnaire form container (TASK-6.8): fetches the questionnaire definition
// (docs/ONBOARDING_QUESTIONNAIRE_SPEC.md + required `q_name` lead-in), walks
// the show_if-gated sequence per the user's own answers (mirroring the
// server-side rule in backend/app/modules/questionnaire/service.py so the
// "Continue"/"Submit" step always matches what the server will accept), and
// submits on completion.
"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorMessage } from "@/components/ui/ErrorMessage";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useToast } from "@/components/ui/ToastProvider";
import { useApiClient } from "@/hooks/useApiClient";
import { ApiError } from "@/services/apiClient";
import {
  effectiveOptions,
  effectiveText,
  findFirstVisibleQuestion,
  findNextVisibleQuestion,
  isAnswered,
} from "@/services/questionnaireBranching";
import { questionnaireService } from "@/services/questionnaireService";
import type { QuestionDefinition, QuestionnaireAnswer } from "@/services/questionnaireService";
import { QuestionStep } from "./QuestionStep";

export function QuestionnaireForm() {
  const router = useRouter();
  const definitionRequest = useApiClient(questionnaireService.getDefinition);
  const submitRequest = useApiClient(questionnaireService.submitResponse);

  const [path, setPath] = useState<string[]>([]);
  const [answers, setAnswers] = useState<Record<string, QuestionnaireAnswer>>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const { showSuccess, showError } = useToast();

  const definitionData = definitionRequest.data;
  const questions = useMemo(() => definitionData?.questions ?? [], [definitionData]);
  const questionsById = useMemo(() => new Map(questions.map((q) => [q.id, q])), [questions]);
  const sectionOrder = useMemo(() => {
    const order: string[] = [];
    for (const question of questions) {
      if (!order.includes(question.section)) order.push(question.section);
    }
    return order;
  }, [questions]);

  function loadDefinition(): void {
    definitionRequest
      .execute()
      .then((definition) => {
        const first = findFirstVisibleQuestion(definition.questions, {});
        if (first) setPath([first.id]);
      })
      .catch(() => {});
  }

  useEffect(() => {
    loadDefinition();
    // definitionRequest.execute has a stable identity (useApiClient memoizes
    // it against the stable questionnaireService.getDefinition reference), so
    // this only re-runs if that ever changed — effectively mount-only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [definitionRequest.execute]);

  const currentQuestionId = path[path.length - 1];
  const rawQuestion = currentQuestionId ? questionsById.get(currentQuestionId) : undefined;
  const currentAnswer = currentQuestionId ? answers[currentQuestionId] : undefined;
  const currentQuestion: QuestionDefinition | undefined = rawQuestion
    ? {
        ...rawQuestion,
        text: effectiveText(rawQuestion, answers),
        options: effectiveOptions(rawQuestion, answers),
      }
    : undefined;
  const nextQuestion = rawQuestion
    ? findNextVisibleQuestion(questions, questionsById, rawQuestion.id, answers)
    : null;
  const isLastStep = rawQuestion !== undefined && nextQuestion === null;
  const canAdvance = rawQuestion ? !rawQuestion.required || isAnswered(currentAnswer) : false;
  const sectionIndex = rawQuestion ? sectionOrder.indexOf(rawQuestion.section) + 1 : 0;

  function handleAnswerChange(value: QuestionnaireAnswer): void {
    if (!currentQuestionId) return;
    setAnswers((prev) => ({ ...prev, [currentQuestionId]: value }));
  }

  function handleBack(): void {
    setPath((prev) => (prev.length > 1 ? prev.slice(0, -1) : prev));
  }

  function handleContinue(): void {
    if (!nextQuestion) return;
    setPath((prev) => [...prev, nextQuestion.id]);
  }

  async function handleSubmit(): Promise<void> {
    setSubmitError(null);
    try {
      const created = await submitRequest.execute(answers, true);
      showSuccess("Your answers were submitted.");
      // Phase 2 default path: seven-pose capture (not the legacy single-photo
      // `/upload` flow). `responseId` is paired with the capture set at
      // Start Analysis time (PHASE2_API_SPEC.md §12.2).
      router.push(`/capture?responseId=${created.id}`);
    } catch (cause) {
      let message: string;
      if (cause instanceof ApiError) {
        // A 422 means the server's validation disagrees with the client's
        // mirror of it (e.g. a missing required question, or an invalid
        // answer) — jump the user straight to the offending question rather
        // than surfacing a generic failure (TASK-6.8 acceptance criterion).
        const problem = cause.errors[0];
        if (problem?.field && questionsById.has(problem.field)) {
          const field = problem.field;
          setPath((prev) => (prev.includes(field) ? prev : [...prev, field]));
        }
        message = cause.message;
      } else {
        message = "An unexpected error occurred. Please try again.";
      }
      setSubmitError(message);
      showError(message);
    }
  }

  if (definitionRequest.error) {
    return <ErrorMessage message={definitionRequest.error.message} onRetry={loadDefinition} />;
  }

  if (!currentQuestion) {
    return <LoadingSpinner message="Loading questionnaire..." />;
  }

  return (
    <Card className="flex flex-col gap-lg w-full">
      {sectionIndex > 0 && (
        <p className="text-sm text-slate m-0">
          Section {sectionIndex} of {sectionOrder.length} — {rawQuestion?.section}
        </p>
      )}
      <QuestionStep
        question={currentQuestion}
        value={currentAnswer}
        onChange={handleAnswerChange}
      />
      {submitError && <ErrorMessage message={submitError} />}
      <div className="flex items-center justify-between gap-md max-lg:flex-wrap max-sm:flex-col-reverse max-sm:items-stretch">
        {path.length > 1 ? (
          <Button
            variant="ghost"
            className="max-lg:min-w-0 max-sm:w-full"
            onClick={handleBack}
            disabled={submitRequest.isLoading}
          >
            Back
          </Button>
        ) : (
          <span />
        )}
        {isLastStep ? (
          <Button
            className="max-sm:w-full"
            onClick={() => void handleSubmit()}
            disabled={!canAdvance || submitRequest.isLoading}
          >
            {submitRequest.isLoading ? "Submitting..." : "Submit"}
          </Button>
        ) : (
          <Button className="max-sm:w-full" onClick={handleContinue} disabled={!canAdvance}>
            Continue
          </Button>
        )}
      </div>
    </Card>
  );
}
