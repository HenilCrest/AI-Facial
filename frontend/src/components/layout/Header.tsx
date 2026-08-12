// Global header layout component (TASK-4.6, nav rewritten TASK-5.6).
"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Logo } from "./Logo";
import { useHasMounted } from "@/hooks/useHasMounted";
import { useSession } from "@/hooks/useSession";
import { userService } from "@/services/userService";

/** Analysis generation / checkout return — keep the chrome quiet so focus stays on progress. */
function isAnalysisFocusPath(pathname: string): boolean {
  return pathname === "/analysis" || pathname.startsWith("/analysis/");
}

export function Header() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, isLoading, setUser } = useSession();
  // Defer auth-dependent nav until after mount so SSR HTML matches the
  // client's first paint (avoids session/isLoading hydration mismatches).
  const hasMounted = useHasMounted();

  const hidePrimaryNav = isAnalysisFocusPath(pathname);
  const isHomePage = pathname === "/";
  // Guest auth links render as soon as we've mounted (user is null while
  // `/auth/me` is in flight). Waiting for `!isLoading` hid Sign In/Sign Up
  // entirely whenever the backend hung — the home CTA has the same dependency.
  const showSignedIn = hasMounted && Boolean(user);
  const showSignedOut = hasMounted && !user;

  async function handleSignOut(): Promise<void> {
    try {
      await userService.signout();
    } finally {
      setUser(null);
      router.replace("/");
    }
  }

  return (
    <header
      // `site-header`/`site-header__brand`/`site-header__link` are also
      // context hooks: globals.css's `body:has(.hero) .site-header ...`
      // rule switches this header to its transparent/on-dark treatment when
      // it floats over the marketing hero or auth shell.
      className="site-header flex items-center justify-between gap-md px-lg py-md border-b border-mist bg-canvas relative z-20 min-w-0 max-sm:px-md max-[480px]:px-md max-[480px]:py-sm"
    >
      <Link
        href="/"
        className="site-header__brand inline-flex items-center gap-sm no-underline text-ink min-w-0 shrink-0"
      >
        <Logo />
        <span className="text-lg font-semibold tracking-tight no-underline text-inherit max-[480px]:text-md">
          MyFace
        </span>
      </Link>
      {!hidePrimaryNav && (
        <nav
          className="site-header__nav flex items-center justify-end flex-wrap gap-y-sm gap-x-md min-w-0 max-sm:gap-y-xs max-sm:gap-x-sm"
          aria-label="Primary"
        >
          {isHomePage && (
            <>
              <Link
                href="/#how-it-works"
                className="site-header__link site-header__link--secondary text-sm text-slate no-underline whitespace-nowrap hover:text-ink max-sm:hidden"
              >
                How it works
              </Link>
              {showSignedIn && (
                <Link
                  href="/dashboard"
                  className="site-header__link text-sm text-slate no-underline whitespace-nowrap hover:text-ink"
                >
                  Dashboard
                </Link>
              )}
            </>
          )}
          {showSignedIn && (
            <button
              type="button"
              onClick={handleSignOut}
              className="group inline-flex items-center justify-center gap-sm rounded-full border border-transparent font-medium cursor-pointer transition duration-150 ease-in-out bg-bloom text-white enabled:hover:bg-bloom-hover px-md py-xs text-sm max-sm:px-md"
              disabled={isLoading}
            >
              Sign out
            </button>
          )}
          {showSignedOut && (
            <>
              <Link
                href="/signin"
                className="site-header__link text-sm text-slate no-underline whitespace-nowrap hover:text-ink"
              >
                Sign in
              </Link>
              <Link
                href="/signup"
                className="group inline-flex items-center justify-center gap-sm rounded-full border border-transparent font-medium cursor-pointer transition duration-150 ease-in-out bg-bloom text-white hover:bg-bloom-hover px-md py-xs text-sm"
              >
                Sign up
              </Link>
            </>
          )}
        </nav>
      )}
    </header>
  );
}
