// Photo upload route (TASK-7.8). Auth-gated via `(protected)/layout.tsx`.
import { UploadForm } from "@/components/upload/UploadForm";

export default function UploadPage() {
  return (
    <section className="px-sm md:px-md py-xl md:py-2xl lg:py-3xl">
      <div className="max-w-[1080px] mx-auto">
        <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate mb-sm">
          Step 2 of 3
        </span>
        <h1 className="text-[clamp(1.75rem,3vw,2.5rem)] font-normal tracking-[-0.02em] leading-[1.15] m-0 mb-xl lg:mb-2xl">
          Upload a clear, front-facing photo
        </h1>
        <p className="max-w-[36rem] mb-lg lg:mb-xl text-slate text-md leading-[1.55]">
          Follow the photo guidelines — the same standards studios use for facial analysis —
          then drop or capture one clear front-facing shot.
        </p>
        <UploadForm />
      </div>
    </section>
  );
}
