// Questionnaire route (TASK-6.8).
import { QuestionnaireForm } from "@/components/questionnaire/QuestionnaireForm";

export default function QuestionnairePage() {
  return (
    <section className="section">
      <div className="section__inner">
        <span className="eyebrow section__eyebrow">Step 1 of 3</span>
        <h1 className="section__heading">A few questions before we measure your features.</h1>
        <QuestionnaireForm />
      </div>
    </section>
  );
}
