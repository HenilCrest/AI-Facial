// Auth-gated route wrapper (TASK-4.8): redirects a signed-out visitor to
// Sign In instead of rendering the wrapped page, per the confirmed
// authentication/ownership invariant (`ARCHITECTURE.md` §9, `BRD.md` §9/§11).
//
// Complements `middleware.ts`, which does a fast cookie-presence check at
// the edge. This component re-verifies against `GET /api/v1/auth/me` so an
// expired or forged cookie cannot render gated UI.
"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { SIGN_IN_PATH } from "@/config/authRoutes";
import { useHasMounted } from "@/hooks/useHasMounted";
import { recordRedirectIntent } from "@/hooks/useRedirectIntent";
import { useSession } from "@/hooks/useSession";

export interface RequireAuthProps {
  children: ReactNode;
}

export function RequireAuth({ children }: RequireAuthProps) {
  const router = useRouter();
  const { user, isLoading } = useSession();
  // Keep SSR and the first client paint identical (loading shell only) so
  // gated page trees cannot hydrate-mismatch against the session bootstrap.
  const hasMounted = useHasMounted();

  useEffect(() => {
    if (!hasMounted || isLoading || user) return;
    const intentPath = `${window.location.pathname}${window.location.search}`;
    recordRedirectIntent(window.location.pathname);
    const next = encodeURIComponent(intentPath);
    router.replace(`${SIGN_IN_PATH}?next=${next}`);
  }, [hasMounted, isLoading, user, router]);

  // Never renders the underlying page (or lets it trigger a data fetch)
  // for a signed-out visitor — only a loading state until either the
  // session resolves to a real user, or the redirect above fires.
  if (!hasMounted || isLoading || !user) {
    return (
      <div className="flex-1 grid place-items-center content-center justify-items-center w-full min-h-full px-md py-2xl box-border">
        <LoadingSpinner stacked message="Checking your session..." />
      </div>
    );
  }

  return <>{children}</>;
}
