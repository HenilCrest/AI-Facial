// Password field with a show/hide toggle — used on Sign In / Sign Up so
// users can verify what they typed without leaving the form.
"use client";

import { useId, useState, type InputHTMLAttributes } from "react";

export interface PasswordInputProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  label?: string;
  error?: string;
}

function EyeIcon({ open }: { open: boolean }) {
  if (open) {
    // "Hide password" — eye with a slash.
    return (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M3 3l18 18"
          stroke="currentColor"
          strokeWidth="1.75"
          strokeLinecap="round"
        />
        <path
          d="M10.6 10.6a2 2 0 0 0 2.8 2.8"
          stroke="currentColor"
          strokeWidth="1.75"
          strokeLinecap="round"
        />
        <path
          d="M9.9 5.1A10.5 10.5 0 0 1 12 5c5 0 9.3 3.1 11 7-.5 1.2-1.2 2.3-2.1 3.2M6.1 6.1C4.2 7.4 2.7 9.1 1.5 12c1.7 3.9 6 7 10.5 7 1.4 0 2.7-.3 3.9-.7"
          stroke="currentColor"
          strokeWidth="1.75"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  }

  // "Show password" — open eye.
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinejoin="round"
      />
      <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="1.75" />
    </svg>
  );
}

export function PasswordInput({
  label = "Password",
  error,
  id,
  className,
  ...rest
}: PasswordInputProps) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;
  const [visible, setVisible] = useState(false);

  return (
    <div className="flex flex-col gap-xs w-full">
      {label && (
        <label className="text-sm font-medium text-ink" htmlFor={fieldId}>
          {label}
        </label>
      )}
      <div className="relative flex items-center w-full">
        <input
          id={fieldId}
          type={visible ? "text" : "password"}
          className={[
            "w-full pr-11 border rounded-sm px-md py-sm text-md bg-canvas text-ink focus:outline focus:outline-2 focus:outline-bloom focus:outline-offset-1 disabled:bg-mist disabled:cursor-not-allowed",
            error ? "border-danger" : "border-mist",
            className ?? "",
          ]
            .filter(Boolean)
            .join(" ")}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${fieldId}-error` : undefined}
          {...rest}
        />
        <button
          type="button"
          className="absolute right-sm top-1/2 -translate-y-1/2 inline-flex items-center justify-center w-8 h-8 p-0 border-0 rounded-sm bg-transparent text-slate cursor-pointer hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-bloom focus-visible:outline-offset-1"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
        >
          <EyeIcon open={visible} />
        </button>
      </div>
      {error && (
        <span className="text-sm text-danger" id={`${fieldId}-error`}>
          {error}
        </span>
      )}
    </div>
  );
}
