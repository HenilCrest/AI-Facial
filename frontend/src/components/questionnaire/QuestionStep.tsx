// Single questionnaire step/branch component (TASK-6.8) — prop-driven, no
// API calls or branching logic of its own; that lives in QuestionnaireForm
// (and the shared questionnaireBranching.ts helpers). The `question` passed
// in is expected to already have its `text`/`options` resolved (interpolated
// `{area}`, dynamic per-area options) — this component only renders.
"use client";

import { useEffect, useId, useRef } from "react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import type { QuestionDefinition, QuestionnaireAnswer } from "@/services/questionnaireService";

export interface QuestionStepProps {
  question: QuestionDefinition;
  value: QuestionnaireAnswer | undefined;
  onChange: (value: QuestionnaireAnswer) => void;
}

function multiSelectHint(question: QuestionDefinition, selectedCount: number): string {
  if (question.max_selections != null) {
    return `You can select more than one — choose up to ${question.max_selections} (${selectedCount} selected).`;
  }
  return "You can select more than one option. Select all that apply.";
}

export function QuestionStep({ question, value, onChange }: QuestionStepProps) {
  const fieldId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    // Autofocus the text control whenever the step changes so typing can
    // start immediately without an extra click.
    if (question.type !== "text") return;
    if (question.required) {
      inputRef.current?.focus();
    } else {
      textareaRef.current?.focus();
    }
  }, [question.id, question.type, question.required]);

  if (question.type === "text") {
    const text = typeof value === "string" ? value : "";
    const maxLength = question.max_length ?? undefined;
    // Required short fields (name) use a single-line input; optional long
    // context keeps a textarea.
    const useSingleLine = question.required === true;
    const placeholder = useSingleLine
      ? "Type your answer here"
      : "Optional — anything else we should factor into your analysis";

    return (
      <fieldset className="border-0 m-0 p-0">
        <label
          className="block text-lg font-semibold text-ink p-0 m-0 mb-sm max-w-[52ch]"
          htmlFor={fieldId}
        >
          {question.text}
          {question.required ? (
            <span className="text-bloom font-normal" aria-hidden="true">
              {" "}
              *
            </span>
          ) : null}
        </label>
        {!question.required && (
          <p className="m-0 mb-sm text-sm text-slate max-w-[52ch]">
            Optional — skip if you have nothing to add. When filled in, this is included in the
            analysis prompt.
          </p>
        )}
        {useSingleLine ? (
          <Input
            id={fieldId}
            ref={inputRef}
            type="text"
            value={text}
            maxLength={maxLength}
            autoComplete="name"
            autoFocus
            required={question.required}
            placeholder={placeholder}
            className="min-h-11 shadow-[inset_0_1px_2px_rgba(34,50,58,0.06)]"
            onChange={(event) => onChange(event.target.value)}
          />
        ) : (
          <textarea
            id={fieldId}
            ref={textareaRef}
            className="w-full min-h-[7.5rem] resize-y font-[inherit] border border-mist rounded-sm px-md py-sm text-md bg-canvas text-ink shadow-[inset_0_1px_2px_rgba(34,50,58,0.06)] placeholder:text-slate/70 focus:outline focus:outline-2 focus:outline-bloom focus:outline-offset-1"
            value={text}
            maxLength={maxLength}
            rows={4}
            autoFocus
            placeholder={placeholder}
            onChange={(event) => onChange(event.target.value)}
          />
        )}
        {maxLength !== undefined && (
          <span className="block text-sm text-slate text-right mt-xs tabular-nums">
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
      <legend className="text-lg font-semibold text-ink p-0 m-0 mb-sm max-w-[52ch]">
        {question.text}
      </legend>
      {isMulti ? (
        <p className="text-sm text-slate m-0 mb-md max-w-[52ch]">
          {multiSelectHint(question, selectedOptions?.length ?? 0)}
        </p>
      ) : (
        <p className="text-sm text-slate m-0 mb-md">Select one option to continue.</p>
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
              className={[
                "max-sm:w-full max-sm:justify-center",
                selected ? "" : "bg-canvas border-mist shadow-sm",
              ].join(" ")}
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
