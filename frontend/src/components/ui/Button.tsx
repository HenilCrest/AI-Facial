// Button UI primitive (TASK-4.3) — prop-driven, no business logic or API calls.
import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
  children: ReactNode;
}

const BASE =
  "group inline-flex items-center justify-center gap-sm rounded-full border border-transparent font-medium cursor-pointer transition duration-150 ease-in-out focus-visible:outline focus-visible:outline-2 focus-visible:outline-bloom focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50";

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-bloom text-white enabled:hover:bg-bloom-hover enabled:hover:-translate-y-px enabled:hover:shadow-[0_8px_20px_rgba(193,104,63,0.28)] enabled:active:translate-y-0 enabled:active:shadow-none",
  secondary: "bg-transparent text-ink border-mist enabled:hover:bg-mist",
  danger: "bg-danger text-white enabled:hover:bg-danger-hover",
  ghost: "bg-transparent text-bloom px-sm enabled:hover:bg-mist",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "px-md py-xs text-sm max-sm:min-h-9",
  md: "px-lg py-sm text-md max-sm:min-h-11",
  lg: "px-xl py-md text-lg max-sm:min-h-11",
};

export function Button({
  variant = "primary",
  size = "md",
  fullWidth = false,
  className,
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  const classes = [
    BASE,
    VARIANT_CLASSES[variant],
    variant === "ghost" ? "" : SIZE_CLASSES[size],
    fullWidth ? "w-full" : "",
    className ?? "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <button type={type} className={classes} {...rest}>
      {children}
    </button>
  );
}
