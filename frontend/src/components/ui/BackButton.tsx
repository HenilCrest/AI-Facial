// Shared back navigation control — pill button (not a bare text link) with
// an explicit in-flow destination so the product path stays predictable.
import Link from "next/link";
import type { ReactNode } from "react";

export interface BackButtonProps {
  href: string;
  children?: ReactNode;
  className?: string;
}

export function BackButton({ href, children = "Back", className }: BackButtonProps) {
  return (
    <Link
      href={href}
      className={[
        "group inline-flex items-center justify-center gap-sm self-start",
        "rounded-full border border-mist bg-canvas text-ink no-underline",
        "font-medium cursor-pointer transition duration-150 ease-in-out",
        "px-md py-xs text-sm shadow-sm",
        "hover:bg-mist hover:border-[color-mix(in_srgb,var(--color-mist)_70%,var(--color-slate))]",
        "focus-visible:outline focus-visible:outline-2 focus-visible:outline-bloom focus-visible:outline-offset-2",
        className ?? "",
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <span
        className="inline-block transition-transform duration-150 group-hover:-translate-x-0.5"
        aria-hidden="true"
      >
        ←
      </span>
      {children}
    </Link>
  );
}
