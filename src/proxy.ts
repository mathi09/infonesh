import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const COOKIE_NAME = "mjrn_session";
const PROTECTED_PREFIXES = [
  "/dashboard",
  "/profile",
  "/projects",
  "/journals",
  "/research-lab",
  "/literature",
  "/writing",
  "/publications",
  "/manuscripts",
  "/grants",
  "/collaboration",
  "/supervision",
  "/impact",
  "/calendar",
  "/reports",
  "/mentor",
  "/admin",
  "/university",
  "/search",
];

// Optimistic check only — real authorization happens server-side per request
// (see src/lib/auth.ts). This just avoids flashing protected UI to signed-out users.
export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isProtected = PROTECTED_PREFIXES.some((p) => pathname.startsWith(p));
  if (!isProtected) return NextResponse.next();

  const hasSession = request.cookies.has(COOKIE_NAME);
  if (!hasSession) {
    const url = new URL("/login", request.url);
    url.searchParams.set("next", pathname);
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/profile/:path*",
    "/projects/:path*",
    "/journals/:path*",
    "/research-lab/:path*",
    "/literature/:path*",
    "/writing/:path*",
    "/publications/:path*",
    "/manuscripts/:path*",
    "/grants/:path*",
    "/collaboration/:path*",
    "/supervision/:path*",
    "/impact/:path*",
    "/calendar/:path*",
    "/reports/:path*",
    "/mentor/:path*",
    "/admin/:path*",
    "/university/:path*",
    "/search/:path*",
  ],
};
