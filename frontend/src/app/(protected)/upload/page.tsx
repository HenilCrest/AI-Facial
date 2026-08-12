// Legacy single-photo upload route (TASK-7.8) — hidden from the normal
// product flow. Phase 2 uses seven-pose `/capture` instead; this page only
// redirects so old bookmarks / deep links still land on the current path.
import { redirect } from "next/navigation";

export default async function UploadPage({
  searchParams,
}: {
  searchParams: Promise<{ responseId?: string }>;
}) {
  const params = await searchParams;
  const responseId = params.responseId;
  if (responseId) {
    redirect(`/capture?responseId=${encodeURIComponent(responseId)}`);
  }
  redirect("/capture");
}
