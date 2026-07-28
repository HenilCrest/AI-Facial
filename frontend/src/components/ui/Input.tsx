// Input UI primitive (TASK-4.3) — prop-driven, no business logic or API calls.
import { useId, type InputHTMLAttributes } from "react";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
}

export function Input({ label, error, id, className, ...rest }: InputProps) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;

  return (
    <div className="ui-field">
      {label && (
        <label className="ui-field__label" htmlFor={fieldId}>
          {label}
        </label>
      )}
      <input
        id={fieldId}
        className={["ui-field__control", error ? "ui-field__control--error" : "", className ?? ""]
          .filter(Boolean)
          .join(" ")}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${fieldId}-error` : undefined}
        {...rest}
      />
      {error && (
        <span className="ui-field__error" id={`${fieldId}-error`}>
          {error}
        </span>
      )}
    </div>
  );
}
