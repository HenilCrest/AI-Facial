// Landing page (TASK-4.1 stub, restyled). Copy is grounded in the confirmed
// user journey (PRD.md §5): questionnaire → photo upload → AI analysis → report.
import Link from "next/link";
import { Card } from "@/components/ui/Card";

const STEPS = [
  {
    title: "Answer 23 questions",
    body: "A short, branching questionnaire personalizes the context behind your features.",
  },
  {
    title: "Upload one photo",
    body: "A guided checklist confirms lighting, angle, and framing before you submit.",
  },
  {
    title: "Get your report",
    body: "A structured, measured analysis — unlocked in full after a one-time payment.",
  },
] as const;

function MeasureStrip() {
  const ticks = Array.from({ length: 21 }, (_, i) => i * 5); // 0, 5, ..., 100

  return (
    <svg
      className="measure-strip"
      viewBox="0 0 1000 48"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <line
        x1={0}
        y1={1}
        x2={1000}
        y2={1}
        style={{ stroke: "var(--color-mist)", strokeWidth: 1 }}
      />
      {ticks.map((tick) => {
        const x = tick * 10;
        const isMajor = tick % 25 === 0;
        const isSignature = tick === 50;
        return (
          <g key={tick}>
            <line
              x1={x}
              y1={1}
              x2={x}
              y2={isMajor ? 15 : 8}
              style={{
                stroke: isSignature ? "var(--color-bloom)" : "var(--color-mist)",
                strokeWidth: isSignature ? 2 : 1,
              }}
            />
            {isMajor && (
              <text
                x={x}
                y={34}
                textAnchor="middle"
                fontSize={11}
                style={{
                  fontFamily: "var(--font-mono)",
                  fill: isSignature ? "var(--color-bloom)" : "var(--color-slate)",
                }}
              >
                {tick}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}

export default function Home() {
  return (
    <>
      <section className="hero full-bleed">
        <div className="hero__inner">
          <span className="hero__stat">
            <span className="hero__stat-dot" aria-hidden="true" />
            23-question personalization
          </span>
          <h1 className="hero__headline">
            Your face,
            <br />
            measured precisely.
          </h1>
          <p className="hero__subhead">
            Answer a short questionnaire, upload one photo, and get a structured, data-backed
            analysis of your facial features — no clinic visit required.
          </p>
          <div className="hero__actions">
            <Link href="/questionnaire" className="ui-button ui-button--primary ui-button--lg">
              Start my analysis
            </Link>
            <Link href="#how-it-works" className="hero__secondary-link">
              See how it works
            </Link>
          </div>
        </div>
        <MeasureStrip />
      </section>

      <section className="section" id="how-it-works">
        <div className="section__inner">
          <span className="eyebrow section__eyebrow">How it works</span>
          <h2 className="section__heading">Three steps between you and your report</h2>
          <div className="step-grid">
            {STEPS.map((step, index) => (
              <Card key={step.title}>
                <span className="step-card__index numeral">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <h3 className="step-card__title">{step.title}</h3>
                <p className="step-card__body">{step.body}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
