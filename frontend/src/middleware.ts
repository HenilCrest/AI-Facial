// Edge auth gate (TASK-4.8 companion): redirects unsigned visitors away from
// protected routes before the page bundle loads, using the presence of the
// HttpOnly `session_token` cookie. `RequireAuth` still re-verifies via
// `GET /api/v1/auth/me` so an expired/forged cookie cannot render gated UI.
import { NextResponse, type NextRequest } from "next/server";
import {
  POST_AUTH_FALLBACK_PATH,
  SESSION_COOKIE_NAME,
  SIGN_IN_PATH,
  isAllowedRedirectPath,
  isAuthPagePath,
  isProtectedPath,
} from "@/config/authRoutes";

export function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = Boolean(request.cookies.get(SESSION_COOKIE_NAME)?.value);

  if (isProtectedPath(pathname) && !hasSession) {
    const signInUrl = request.nextUrl.clone();
    signInUrl.pathname = SIGN_IN_PATH;
    signInUrl.search = "";
    if (isAllowedRedirectPath(pathname)) {
      signInUrl.searchParams.set("next", `${pathname}${search}`);
    }
    return NextResponse.redirect(signInUrl);
  }

  if (isAuthPagePath(pathname) && hasSession) {
    const destination = request.nextUrl.clone();
    destination.pathname = POST_AUTH_FALLBACK_PATH;
    destination.search = "";
    return NextResponse.redirect(destination);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/questionnaire",
    "/questionnaire/:path*",
    "/capture",
    "/capture/:path*",
    "/upload",
    "/upload/:path*",
    "/analysis",
    "/analysis/:path*",
    "/dashboard",
    "/dashboard/:path*",
    "/reports",
    "/reports/:path*",
    "/signin",
    "/signup",
  ],
};
