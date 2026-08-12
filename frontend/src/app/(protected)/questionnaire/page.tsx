// Questionnaire route (TASK-6.8). Auth-gated via `(protected)/layout.tsx`.
import { BackButton } from "@/components/ui/BackButton";
import { QuestionnaireForm } from "@/components/questionnaire/QuestionnaireForm";

export default function QuestionnairePage() {
  return (
    <section className="px-sm md:px-md py-lg md:py-xl lg:py-2xl">
      <div className="max-w-[1120px] mx-auto flex flex-col">
        <BackButton href="/dashboard" className="mb-lg max-sm:mb-md">
          Back to dashboard
        </BackButton>
        <span className="inline-block font-mono text-xs font-medium tracking-[0.08em] uppercase text-slate mb-sm">
          Step 1 of 3
        </span>
        <h1 className="text-[clamp(1.75rem,3vw,2.5rem)] font-normal tracking-[-0.02em] leading-[1.15] m-0 mb-xl lg:mb-2xl">
          A few questions before we measure your features.
        </h1>
        <QuestionnaireForm />
      </div>
    </section>
  );
}
