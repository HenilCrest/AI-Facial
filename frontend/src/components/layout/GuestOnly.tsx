// Guest-only wrapper for Sign In / Sign Up: if a session is already live,
// send the visitor to the post-auth fallback instead of showing the form.
"use client";

import { useEffect, type ReactNode } from "react";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { POST_AUTH_FALLBACK_PATH } from "@/config/authRoutes";
import { useHasMounted } from "@/hooks/useHasMounted";
import { useSession } from "@/hooks/useSession";

export interface GuestOnlyProps {
  children: ReactNode;
}

export function GuestOnly({ children }: GuestOnlyProps) {
  const { user, isLoading } = useSession();
  // Match SSR: always show the checking state until the client has mounted
  // and the session fetch has settled — otherwise AuthShell markup can differ
  // between server HTML and the first client render.
  const hasMounted = useHasMounted();

  useEffect(() => {
    if (!hasMounted || isLoading || !user) return;
    window.location.href = POST_AUTH_FALLBACK_PATH;
  }, [hasMounted, isLoading, user]);

  if (!hasMounted || isLoading || user) {
    return (
      <div className="flex-1 grid place-items-center content-center justify-items-center w-full min-h-full px-md py-2xl box-border">
        <LoadingSpinner stacked message="Checking your session..." />
      </div>
    );
  }

  return <>{children}</>;
}
