// Shared visual shell for sign-in / sign-up — mirrors the landing hero's
// measurement-led register (void atmosphere + face landmarks) so auth pages
// feel like the same product, not a blank form on white.
import type { ReactNode } from "react";
import { FaceWireframe } from "@/components/marketing/FaceWireframe";

export interface AuthShellProps {
  eyebrow: string;
  heading: string;
  description: string;
  children: ReactNode;
}

function ViewfinderCorners() {
  return (
    <svg className="auth-shell__corners" viewBox="0 0 100 100" aria-hidden="true">
      <path d="M18 8H8v10" />
      <path d="M82 8h10v10" />
      <path d="M18 92H8V82" />
      <path d="M82 92h10V82" />
    </svg>
  );
}

export function AuthShell({ eyebrow, heading, description, children }: AuthShellProps) {
  return (
    <section
      // `auth-shell` is also a context hook: `body:has(.auth-shell)` in
      // globals.css switches the shared Header/Footer to their dark treatment.
      className="auth-shell relative isolate overflow-hidden min-h-screen min-h-[100dvh] flex flex-col bg-[#0a1012] text-on-dark pt-[4.5rem] w-full max-w-full max-sm:pt-16"
    >
      <div className="auth-shell__atmosphere" aria-hidden="true" />

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)] items-stretch w-full max-w-[1120px] mx-auto gap-xl lg:gap-2xl px-sm sm:px-md pt-md lg:pt-xl pb-xl lg:pb-2xl">
        <aside className="auth-shell__brand hidden lg:flex flex-col justify-center items-center gap-xl py-lg">
          <div className="relative w-[min(100%,280px)] aspect-[4/5] grid place-items-center">
            <div className="auth-shell__stage-glow" aria-hidden="true" />
            <ViewfinderCorners />
            <div className="auth-shell__scan" aria-hidden="true" />
            <FaceWireframe />
          </div>
          <p className="m-0 max-w-[16rem] text-center text-sm leading-[1.55] text-[rgba(250,250,250,0.55)] tracking-[0.01em]">
            Structured facial analysis —
            <br />
            measured, not guessed.
          </p>
        </aside>

        <div className="auth-shell__panel flex flex-col justify-center gap-xl p-lg md:p-xl lg:p-2xl rounded-lg bg-[linear-gradient(165deg,rgba(250,250,250,0.98)_0%,rgba(244,247,248,0.96)_100%)] border border-[rgba(228,233,235,0.65)] shadow-[0_24px_64px_rgba(0,0,0,0.35),0_0_0_1px_rgba(255,255,255,0.04)_inset] text-ink">
          <div className="flex flex-col gap-sm">
            <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-bloom">
              {eyebrow}
            </span>
            <h1 className="m-0 text-[clamp(1.5rem,6vw,1.75rem)] lg:text-[clamp(1.75rem,3vw,2.25rem)] font-[650] tracking-[-0.03em] leading-[1.15] text-ink">
              {heading}
            </h1>
            <p className="m-0 max-w-[28rem] text-md leading-[1.55] text-slate">{description}</p>
          </div>
          {children}
        </div>
      </div>
    </section>
  );
}
