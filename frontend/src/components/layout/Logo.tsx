// Original mark for "MyFace" — hand-authored SVG, no third-party asset or
// font glyph, so it carries no licensing/attribution obligation. Motif:
// scan-corner brackets (viewfinder) around a simple face silhouette, echoing
// the product's actual job — measuring a face.
export interface LogoProps {
  size?: number;
}

export function Logo({ size = 28 }: LogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path
        d="M3 10V6a3 3 0 0 1 3-3h4"
        stroke="var(--color-bloom)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M29 10V6a3 3 0 0 0-3-3h-4"
        stroke="var(--color-bloom)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M3 22v4a3 3 0 0 0 3 3h4"
        stroke="var(--color-bloom)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M29 22v4a3 3 0 0 1-3 3h-4"
        stroke="var(--color-bloom)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <ellipse cx="16" cy="17" rx="6" ry="7" stroke="currentColor" strokeWidth="1.6" />
      <circle cx="13.5" cy="15" r="1" fill="currentColor" />
      <circle cx="18.5" cy="15" r="1" fill="currentColor" />
      <path
        d="M13 20.5c1.4 1 4.6 1 6 0"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="round"
      />
    </svg>
  );
}
