// Select UI primitive (TASK-4.3) — prop-driven, no business logic or API calls.
import { useId, type SelectHTMLAttributes } from "react";

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  options: SelectOption[];
  placeholder?: string;
}

export function Select({
  label,
  error,
  options,
  placeholder,
  id,
  className,
  ...rest
}: SelectProps) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;

  return (
    <div className="flex flex-col gap-xs w-full">
      {label && (
        <label className="text-sm font-medium text-ink" htmlFor={fieldId}>
          {label}
        </label>
      )}
      <select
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
      >
        {placeholder && (
          <option value="" disabled>
            {placeholder}
          </option>
        )}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      {error && (
        <span className="text-sm text-danger" id={`${fieldId}-error`}>
          {error}
        </span>
      )}
    </div>
  );
}
