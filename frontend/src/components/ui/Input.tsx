// Input UI primitive (TASK-4.3) — prop-driven, no business logic or API calls.
import { forwardRef, useId, type InputHTMLAttributes } from "react";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { label, error, id, className, ...rest },
  ref,
) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;

  return (
    <div className="flex flex-col gap-xs w-full">
      {label && (
        <label className="text-sm font-medium text-ink" htmlFor={fieldId}>
          {label}
        </label>
      )}
      <input
        ref={ref}
        id={fieldId}
        className={[
          "border rounded-sm px-md py-sm text-md bg-canvas text-ink focus:outline focus:outline-2 focus:outline-bloom focus:outline-offset-1 disabled:bg-mist disabled:cursor-not-allowed",
          error ? "border-danger" : "border-mist",
          className ?? "",
        ]
          .filter(Boolean)
          .join(" ")}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${fieldId}-error` : undefined}
        {...rest}
      />
      {error && (
        <span className="text-sm text-danger" id={`${fieldId}-error`}>
          {error}
        </span>
      )}
    </div>
  );
});
