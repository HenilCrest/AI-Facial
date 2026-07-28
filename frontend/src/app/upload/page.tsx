// Photo upload route (TASK-7.8).
import { UploadForm } from "@/components/upload/UploadForm";

export default function UploadPage() {
  return (
    <section className="section">
      <div className="section__inner">
        <span className="eyebrow section__eyebrow">Step 2 of 3</span>
        <h1 className="section__heading">Upload a clear, front-facing photo.</h1>
        <UploadForm />
      </div>
    </section>
  );
}
