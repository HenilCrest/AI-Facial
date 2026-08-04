// Home-page CTA: resolves signed-in vs signed-out before navigating, so the
// visitor sees a loader on the landing page instead of briefly hitting
// `/questionnaire` and bouncing through `RequireAuth` to Sign In.
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { recordRedirectIntent } from "@/hooks/useRedirectIntent";
import { useSession } from "@/hooks/useSession";

const QUESTIONNAIRE_PATH = "/questionnaire";
const SIGNIN_PATH = "/signin";

export function StartAnalysisCta() {
  const router = useRouter();
  const { user, isLoading } = useSession();
  const [isResolving, setIsResolving] = useState(false);

  useEffect(() => {
    if (!isResolving || isLoading) return;

    if (user) {
      router.push(QUESTIONNAIRE_PATH);
      return;
    }

    recordRedirectIntent(QUESTIONNAIRE_PATH);
    router.push(SIGNIN_PATH);
  }, [isResolving, isLoading, user, router]);

  return (
    <>
      <button
        type="button"
        className="group inline-flex items-center justify-center gap-sm rounded-full border border-transparent font-medium cursor-pointer transition duration-150 ease-in-out bg-bloom text-white enabled:hover:bg-bloom-hover px-lg py-sm text-md disabled:cursor-not-allowed disabled:opacity-50"
        disabled={isResolving}
        onClick={() => setIsResolving(true)}
      >
        Start my analysis{" "}
        <span
          className="inline-block transition-transform duration-150 group-hover:translate-x-0.5"
          aria-hidden="true"
        >
          →
        </span>
      </button>

      {isResolving && (
        <div
          className="fixed inset-0 z-50 grid place-items-center bg-[rgba(10,16,18,0.72)] backdrop-blur-md"
          role="status"
          aria-live="polite"
        >
          <div className="text-[rgba(250,250,250,0.85)] text-md">
            <LoadingSpinner message="Loading..." />
          </div>
        </div>
      )}
    </>
  );
}
