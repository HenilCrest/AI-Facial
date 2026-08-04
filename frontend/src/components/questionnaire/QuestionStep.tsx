// Single questionnaire step/branch component (TASK-6.8) — prop-driven, no
// API calls or branching logic of its own; that lives in QuestionnaireForm
// (and the shared questionnaireBranching.ts helpers). The `question` passed
// in is expected to already have its `text`/`options` resolved (interpolated
// `{area}`, dynamic per-area options) — this component only renders.
"use client";

import { useId } from "react";
import { Button } from "@/components/ui/Button";
import type { QuestionDefinition, QuestionnaireAnswer } from "@/services/questionnaireService";

export interface QuestionStepProps {
  question: QuestionDefinition;
  value: QuestionnaireAnswer | undefined;
  onChange: (value: QuestionnaireAnswer) => void;
}

export function QuestionStep({ question, value, onChange }: QuestionStepProps) {
  const fieldId = useId();

  if (question.type === "text") {
    const text = typeof value === "string" ? value : "";
    const maxLength = question.max_length ?? undefined;

    return (
      <fieldset className="border-0 m-0 p-0">
        <label
          className="block text-lg font-semibold text-ink p-0 m-0 mb-md max-w-[52ch]"
          htmlFor={fieldId}
        >
          {question.text}
        </label>
        <textarea
          id={fieldId}
          className="w-full resize-y font-[inherit] border border-mist rounded-sm px-md py-sm text-md bg-canvas text-ink focus:outline focus:outline-2 focus:outline-bloom focus:outline-offset-1"
          value={text}
          maxLength={maxLength}
          rows={4}
          onChange={(event) => onChange(event.target.value)}
        />
        {maxLength !== undefined && (
          <span className="block text-sm text-slate text-right mt-xs">
            {text.length}/{maxLength}
          </span>
        )}
      </fieldset>
    );
  }

  const isMulti = question.type === "multi_select";
  const selectedOptions = isMulti ? ((value as string[] | undefined) ?? []) : undefined;
  const atMaxSelections =
    isMulti &&
    question.max_selections !== undefined &&
    question.max_selections !== null &&
    (selectedOptions?.length ?? 0) >= question.max_selections;

  function isSelected(option: string): boolean {
    return isMulti ? (selectedOptions?.includes(option) ?? false) : value === option;
  }

  function handleSelect(option: string): void {
    if (!isMulti) {
      onChange(option);
      return;
    }
    const current = selectedOptions ?? [];
    if (current.includes(option)) {
      onChange(current.filter((selected) => selected !== option));
      return;
    }
    if (atMaxSelections) return;
    onChange([...current, option]);
  }

  return (
    <fieldset className="border-0 m-0 p-0">
      <legend className="text-lg font-semibold text-ink p-0 m-0 mb-md max-w-[52ch]">
        {question.text}
      </legend>
      {isMulti && question.max_selections != null && (
        <p className="text-sm text-slate m-0 mb-sm">
          Choose up to {question.max_selections} ({selectedOptions?.length ?? 0} selected)
        </p>
      )}
      <div
        className="flex flex-wrap gap-sm max-sm:flex-col max-sm:items-stretch"
        role={isMulti ? "group" : "radiogroup"}
        aria-label={question.text}
      >
        {question.options.map((option) => {
          const selected = isSelected(option);
          return (
            <Button
              key={option}
              type="button"
              variant={selected ? "primary" : "secondary"}
              className="max-sm:w-full max-sm:justify-center"
              aria-pressed={selected}
              disabled={isMulti && !selected && atMaxSelections}
              onClick={() => handleSelect(option)}
            >
              {option}
            </Button>
          );
        })}
      </div>
    </fieldset>
  );
}
