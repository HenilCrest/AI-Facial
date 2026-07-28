// Design tokens (TASK-4.5) — single source of truth for shared components (TASK-4.3).
// Palette and type direction are deliberately modeled on the clinical, data-forward
// register of the client's own reference platform (Qoves.com, per PRD.md §1/§4):
// a cool charcoal/blue-grey "measurement" system with one warm accent reserved for
// the thing the product actually does — point at a specific feature or number.
export const theme = {
  colors: {
    void: "#0B0F10", // near-black hero/inverted surfaces
    ink: "#22323A", // primary text on light surfaces
    canvas: "#FAFAFA", // page background
    mist: "#E4E9EB", // hairlines, borders, subtle fills
    slate: "#6E8088", // muted/secondary text
    bloom: "#C1683F", // single warm accent — primary CTA, focus, "you are here" markers
    bloomHover: "#A8532F",
    danger: "#B3311C",
    dangerHover: "#8F2716",
    onDark: "#FAFAFA",
  },
  spacing: {
    xs: "4px",
    sm: "8px",
    md: "16px",
    lg: "24px",
    xl: "32px",
    "2xl": "48px",
    "3xl": "80px",
  },
  radius: {
    sm: "4px",
    md: "8px",
    lg: "16px",
    full: "9999px",
  },
  typography: {
    fontSans: "var(--font-sans)",
    fontMono: "var(--font-mono)",
    fontSizeSm: "0.875rem",
    fontSizeMd: "1rem",
    fontSizeLg: "1.25rem",
    fontSizeXl: "1.5rem",
    fontWeightRegular: 400,
    fontWeightMedium: 500,
    fontWeightBold: 700,
  },
  shadow: {
    sm: "0 1px 2px rgba(11, 15, 16, 0.06)",
    md: "0 12px 32px rgba(11, 15, 16, 0.10)",
  },
} as const;

export type Theme = typeof theme;
