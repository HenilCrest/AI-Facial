// Guest-only wrapper for Sign In / Sign Up: if a session is already live,
// send the visitor to the post-auth fallback instead of showing the form.
"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { POST_AUTH_FALLBACK_PATH } from "@/config/authRoutes";
import { useHasMounted } from "@/hooks/useHasMounted";
import { useSession } from "@/hooks/useSession";

export interface GuestOnlyProps {
  children: ReactNode;
}

export function GuestOnly({ children }: GuestOnlyProps) {
  const router = useRouter();
  const { user, isLoading } = useSession();
  // Match SSR: always show the checking state until the client has mounted
  // and the session fetch has settled — otherwise AuthShell markup can differ
  // between server HTML and the first client render.
  const hasMounted = useHasMounted();
  // Only bounce visitors who arrived already signed in. Do not react when
  // `user` flips during this mount (successful sign-in navigates explicitly
  // via the form handler + `setUser`).
  const settledRef = useRef(false);

  useEffect(() => {
    if (!hasMounted || isLoading || settledRef.current) return;
    settledRef.current = true;
    if (user) {
      router.replace(POST_AUTH_FALLBACK_PATH);
    }
  }, [hasMounted, isLoading, user, router]);

  if (!hasMounted || isLoading || user) {
    return (
      <div className="flex-1 grid place-items-center content-center justify-items-center w-full min-h-full px-md py-2xl box-border">
        <LoadingSpinner stacked message="Checking your session..." />
      </div>
    );
  }

  return <>{children}</>;
}
