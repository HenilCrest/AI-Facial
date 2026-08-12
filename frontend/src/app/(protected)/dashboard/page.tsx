// User dashboard route (TASK-11.2): past reports list + summary stats
// (`ARCHITECTURE.md` §4.9). Auth-gated via `(protected)/layout.tsx`.
// Seven-pose capture runs immediately after the questionnaire (`/capture`),
// so there is no dashboard "continue capture" resume card.
import Link from "next/link";
import { ReportList } from "@/components/dashboard/ReportList";

export default function DashboardPage() {
  return (
    <section className="relative isolate flex-1 overflow-hidden px-sm md:px-md py-lg md:py-xl lg:py-2xl">
      <div className="pointer-events-none absolute inset-0 -z-10" aria-hidden="true" />
      <div className="flex flex-col gap-xl w-full max-w-[1120px] mx-auto">
        <header className="flex items-end justify-between gap-lg flex-wrap pb-lg border-b border-[color-mix(in_srgb,var(--color-mist)_85%,var(--color-slate))] max-sm:items-stretch">
          <div className="flex flex-col gap-sm max-w-[42rem]">
            <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate">
              Dashboard
            </span>
            <h1 className="text-[clamp(1.75rem,3vw,2.5rem)] font-normal tracking-[-0.02em] leading-[1.15] m-0">
              Your reports
            </h1>
            <p className="m-0 text-slate text-md leading-[1.55]">
              Track every analysis — finish payment on locked reports, or open one that&apos;s ready
              to read.
            </p>
          </div>
          <Link
            href="/questionnaire"
            className="group inline-flex items-center justify-center gap-sm rounded-full border border-transparent font-medium cursor-pointer transition duration-150 ease-in-out bg-bloom text-white hover:bg-bloom-hover hover:-translate-y-px hover:shadow-[0_8px_20px_rgba(193,104,63,0.28)] px-lg py-sm text-md max-sm:w-full max-sm:justify-center"
          >
            Start analysis{" "}
            <span
              className="inline-block transition-transform duration-150 group-hover:translate-x-0.5"
              aria-hidden="true"
            >
              →
            </span>
          </Link>
        </header>
        <ReportList />
      </div>
    </section>
  );
}
