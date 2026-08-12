// Landing page (TASK-4.1 stub, restyled). Copy is grounded in the confirmed
// user journey: questionnaire → seven-pose capture → AI analysis → report.
import Link from "next/link";
import { Card } from "@/components/ui/Card";
import { FaceWireframe } from "@/components/marketing/FaceWireframe";
import { StartAnalysisCta } from "@/components/marketing/StartAnalysisCta";

const STEPS = [
  {
    title: "Answer a few questions",
    body: "A short, branching questionnaire personalizes the context behind your features.",
  },
  {
    title: "Capture seven poses",
    body: "A guided checklist walks you through front, profile, angle, smile, and top-of-head shots.",
  },
  {
    title: "Get your report",
    body: "A structured, measured analysis — unlocked in full after a one-time payment.",
  },
] as const;

function MeasureStrip() {
  const ticks = Array.from({ length: 21 }, (_, i) => i * 5);

  return (
    <svg
      className="measure-strip block w-full h-12 shrink-0"
      viewBox="0 0 1000 48"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <line x1={0} y1={1} x2={1000} y2={1} stroke="rgba(228,233,235,0.28)" strokeWidth={1} />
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
              stroke={isSignature ? "var(--color-bloom)" : "rgba(228,233,235,0.28)"}
              strokeWidth={isSignature ? 2 : 1}
            />
            {isMajor && (
              <text
                x={x}
                y={34}
                textAnchor="middle"
                fontSize={11}
                fontFamily="var(--font-mono)"
                fill={isSignature ? "var(--color-bloom)" : "rgba(228,233,235,0.45)"}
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

function ViewfinderCorners() {
  return (
    <svg className="hero__corners" viewBox="0 0 100 100" aria-hidden="true">
      <path d="M18 8H8v10" />
      <path d="M82 8h10v10" />
      <path d="M18 92H8V82" />
      <path d="M82 92h10V82" />
    </svg>
  );
}

export default function Home() {
  return (
    <>
      <section
        // `hero` is also a context hook: `body:has(.hero)` in globals.css
        // switches the shared Header to its transparent/on-dark treatment.
        className="hero relative isolate overflow-hidden bg-[#0a1012] text-on-dark pt-[7.5rem] min-h-[min(100vh,920px)] flex flex-col justify-end w-full max-w-full max-lg:min-h-0 max-lg:pt-[6.5rem] max-[480px]:pt-[5.25rem] max-[480px]:pb-xl"
      >
        <div className="hero__atmosphere" aria-hidden="true" />
        <div className="max-w-[1120px] mx-auto pb-2xl w-full flex-1 flex items-center">
          <div className="grid grid-cols-1 lg:grid-cols-[1.05fr_0.95fr] items-center gap-2xl lg:gap-xl w-full">
            <div className="flex flex-col items-start gap-lg max-[480px]:gap-md">
              <h1 className="hero__headline text-[clamp(1.85rem,4.5vw,4.25rem)] font-medium leading-[1.15] tracking-[-0.025em] m-0 max-w-[18ch] text-[rgba(250,250,250,0.88)]">
                Your face,
                <br />
                measured precisely.
              </h1>
              <p className="hero__subhead text-lg max-lg:text-md font-normal leading-[1.55] text-[rgba(250,250,250,0.58)] max-w-[38ch] m-0">
                Answer a short questionnaire, capture seven guided poses, and get a structured
                analysis of your facial features — no clinic visit required.
              </p>
              <div className="hero__actions flex items-center gap-lg flex-wrap mt-sm [&>*]:max-w-full max-lg:w-full max-[480px]:flex-col max-[480px]:items-stretch max-[480px]:gap-md">
                <StartAnalysisCta />
                <Link
                  href="#how-it-works"
                  className="hero__secondary-link text-sm text-[rgba(250,250,250,0.72)] no-underline border-b border-[rgba(250,250,250,0.28)] pb-0.5 transition-colors hover:text-on-dark hover:border-[rgba(250,250,250,0.7)] max-[480px]:text-center"
                >
                  See how it works
                </Link>
              </div>
            </div>

            <div className="hero__visual flex justify-center order-first lg:order-none max-w-[280px] lg:max-w-none mx-auto lg:mx-0">
              <div className="relative w-full max-w-[400px] p-lg">
                <div className="hero__stage-glow" aria-hidden="true" />
                <ViewfinderCorners />
                <div className="hero__scan" aria-hidden="true" />
                <FaceWireframe />
              </div>
            </div>
          </div>
        </div>
        <MeasureStrip />
      </section>

      <section className="px-sm md:px-md py-lg md:py-xl lg:py-2xl" id="how-it-works">
        <div className="max-w-[1120px] mx-auto">
          <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate mb-sm">
            How it works
          </span>
          <h2 className="text-[clamp(1.75rem,3vw,2.5rem)] font-normal tracking-[-0.02em] leading-[1.15] m-0 mb-xl md:mb-2xl">
            Three steps between you and your report
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-lg">
            {STEPS.map((step, index) => (
              <Card key={step.title}>
                <span className="block font-mono tabular-nums text-sm text-bloom mb-md">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <h3 className="text-lg font-semibold m-0 mb-xs tracking-[-0.01em]">{step.title}</h3>
                <p className="text-sm text-slate m-0 leading-[1.6]">{step.body}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
