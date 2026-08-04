// Decorative landing-page illustration only (not real analysis output).
// Hand-authored SVG face landmark diagram — free to use, no external asset
// or licensing/attribution. Suggests the MediaPipe-style landmark stage the
// product actually runs (ARCHITECTURE.md §6).
type Landmark = {
  id: string;
  x: number;
  y: number;
  accent?: boolean;
};

/** Frontal face proportions on a 320×400 artboard. */
const LANDMARKS: Landmark[] = [
  { id: "hl-l", x: 118, y: 72 },
  { id: "hl-c", x: 160, y: 58 },
  { id: "hl-r", x: 202, y: 72 },
  { id: "tp-l", x: 92, y: 118 },
  { id: "tp-r", x: 228, y: 118 },
  { id: "br-lo", x: 112, y: 132 },
  { id: "br-li", x: 138, y: 128 },
  { id: "br-ri", x: 182, y: 128 },
  { id: "br-ro", x: 208, y: 132 },
  { id: "e-lo", x: 114, y: 158 },
  { id: "e-lc", x: 128, y: 156, accent: true },
  { id: "e-li", x: 142, y: 158 },
  { id: "e-ri", x: 178, y: 158 },
  { id: "e-rc", x: 192, y: 156, accent: true },
  { id: "e-ro", x: 206, y: 158 },
  { id: "n-root", x: 160, y: 148 },
  { id: "n-tip", x: 160, y: 212, accent: true },
  { id: "n-al", x: 146, y: 208 },
  { id: "n-ar", x: 174, y: 208 },
  { id: "ch-l", x: 100, y: 198 },
  { id: "ch-r", x: 220, y: 198 },
  { id: "m-l", x: 132, y: 248 },
  { id: "m-c", x: 160, y: 252 },
  { id: "m-r", x: 188, y: 248 },
  { id: "m-ul", x: 160, y: 242 },
  { id: "j-l", x: 108, y: 268 },
  { id: "j-r", x: 212, y: 268 },
  { id: "chin", x: 160, y: 318 },
];

const MESH_EDGES: Array<[string, string]> = [
  ["hl-l", "hl-c"],
  ["hl-c", "hl-r"],
  ["hl-l", "tp-l"],
  ["hl-r", "tp-r"],
  ["tp-l", "br-lo"],
  ["tp-r", "br-ro"],
  ["br-lo", "br-li"],
  ["br-ri", "br-ro"],
  ["br-li", "e-lc"],
  ["br-ri", "e-rc"],
  ["e-lo", "e-lc"],
  ["e-lc", "e-li"],
  ["e-ri", "e-rc"],
  ["e-rc", "e-ro"],
  ["e-li", "n-root"],
  ["e-ri", "n-root"],
  ["n-root", "n-tip"],
  ["n-tip", "n-al"],
  ["n-tip", "n-ar"],
  ["e-lc", "e-rc"],
  ["ch-l", "n-al"],
  ["ch-r", "n-ar"],
  ["n-al", "m-l"],
  ["n-ar", "m-r"],
  ["m-l", "m-ul"],
  ["m-ul", "m-r"],
  ["m-l", "m-c"],
  ["m-c", "m-r"],
  ["m-l", "j-l"],
  ["m-r", "j-r"],
  ["j-l", "chin"],
  ["j-r", "chin"],
  ["tp-l", "ch-l"],
  ["tp-r", "ch-r"],
  ["ch-l", "j-l"],
  ["ch-r", "j-r"],
];

const CALLOUTS = [
  {
    id: "e-rc",
    label: "1:1 SPACING",
    lx: 234,
    ly: 148,
    ax: 208,
    ay: 154,
  },
  {
    id: "n-tip",
    label: "0.33 THIRDS",
    lx: 234,
    ly: 220,
    ax: 180,
    ay: 214,
  },
] as const;

function Contour({
  d,
  className,
  delay,
}: {
  d: string;
  className?: string;
  delay?: string;
}) {
  return (
    <path
      className={className ? `face-viz__contour ${className}` : "face-viz__contour"}
      d={d}
      pathLength={1}
      style={delay ? { animationDelay: delay } : undefined}
    />
  );
}

function landmarkById(id: string): Landmark {
  const found = LANDMARKS.find((p) => p.id === id);
  if (!found) {
    throw new Error(`Unknown landmark id: ${id}`);
  }
  return found;
}

export function FaceWireframe() {
  return (
    <div className="face-viz w-full max-w-[340px] relative">
      <svg
        className="face-viz__svg"
        viewBox="0 0 320 400"
        role="img"
        aria-label="Illustrative diagram of a face landmark mesh used for measurement"
      >
        <defs>
          <linearGradient id="face-fill" x1="20%" y1="0%" x2="80%" y2="100%">
            <stop offset="0%" stopColor="rgba(250,250,250,0.055)" />
            <stop offset="100%" stopColor="rgba(250,250,250,0)" />
          </linearGradient>
          <radialGradient id="face-scan-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="rgba(193,104,63,0.35)" />
            <stop offset="100%" stopColor="rgba(193,104,63,0)" />
          </radialGradient>
        </defs>

        <ellipse
          className="face-viz__plate"
          cx="160"
          cy="190"
          rx="90"
          ry="122"
          fill="url(#face-fill)"
        />

        {/* Soft moving highlight that tracks the analysis scan */}
        <ellipse
          className="face-viz__scan-band"
          cx="160"
          cy="190"
          rx="88"
          ry="28"
          fill="url(#face-scan-glow)"
          aria-hidden="true"
        />

        {/* Outer contour — oval head with jaw taper */}
        <Contour
          className="face-viz__contour--primary"
          delay="0.05s"
          d="M160 52
             C198 52 228 78 236 118
             C244 158 236 210 220 252
             C204 294 180 322 160 328
             C140 322 116 294 100 252
             C84 210 76 158 84 118
             C92 78 122 52 160 52Z"
        />

        <Contour delay="0.15s" d="M100 118 C118 78 140 58 160 58 C180 58 202 78 220 118" />
        <Contour delay="0.25s" d="M108 136 C118 126 130 124 144 130" />
        <Contour delay="0.28s" d="M176 130 C190 124 202 126 212 136" />

        <Contour
          className="face-viz__contour--feature"
          delay="0.35s"
          d="M112 158 C120 148 136 148 144 158 C136 166 120 166 112 158Z"
        />
        <Contour
          className="face-viz__contour--feature"
          delay="0.38s"
          d="M176 158 C184 148 200 148 208 158 C200 166 184 166 176 158Z"
        />

        <circle className="face-viz__pupil" cx="128" cy="156" r="2.5" />
        <circle className="face-viz__pupil" cx="192" cy="156" r="2.5" />

        <Contour
          className="face-viz__contour--feature"
          delay="0.45s"
          d="M160 148 L160 200 C152 210 148 212 146 208 M160 200 C168 210 172 212 174 208"
        />
        <Contour
          className="face-viz__contour--feature"
          delay="0.55s"
          d="M132 248 C144 242 176 242 188 248 C176 258 144 258 132 248Z"
        />

        {/* Landmark mesh — drawn after contours, before dots */}
        <g className="face-viz__mesh" aria-hidden="true">
          {MESH_EDGES.map(([a, b], i) => {
            const from = landmarkById(a);
            const to = landmarkById(b);
            return (
              <line
                key={`${a}-${b}`}
                className="face-viz__mesh-edge"
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                style={{ animationDelay: `${0.55 + i * 0.018}s` }}
              />
            );
          })}
        </g>

        {/* Measurement guides */}
        <line className="face-viz__guide" x1="128" y1="156" x2="192" y2="156" />
        <line
          className="face-viz__guide face-viz__guide--vertical"
          x1="160"
          y1="58"
          x2="160"
          y2="328"
        />
        <line className="face-viz__guide" x1="100" y1="128" x2="220" y2="128" />
        <line className="face-viz__guide" x1="110" y1="212" x2="210" y2="212" />

        {CALLOUTS.map((c, i) => (
          <g
            key={c.id}
            className="face-viz__callout"
            style={{ animationDelay: `${1.15 + i * 0.18}s` }}
          >
            <line
              x1={c.ax}
              y1={c.ay}
              x2={c.lx - 4}
              y2={c.ly}
              className="face-viz__leader"
            />
            <text x={c.lx} y={c.ly + 3} className="face-viz__label">
              {c.label}
            </text>
          </g>
        ))}

        {LANDMARKS.map((p, i) => (
          <g key={p.id} className="face-viz__node">
            {p.accent && (
              <circle
                className="face-viz__ring"
                cx={p.x}
                cy={p.y}
                r={8}
                style={{ animationDelay: `${0.7 + i * 0.035}s` }}
              />
            )}
            <circle
              className={
                p.accent ? "face-viz__dot face-viz__dot--accent" : "face-viz__dot"
              }
              cx={p.x}
              cy={p.y}
              r={p.accent ? 3.5 : 2.2}
              style={{ animationDelay: `${0.65 + i * 0.035}s` }}
            />
          </g>
        ))}
      </svg>
    </div>
  );
}
