"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { safeNextPath } from "@/lib/auth/next-path";
import { useAppSelector } from "@/lib/store";

/**
 * On the sign-in pages: once a user is signed in (just now, or already), move them on.
 * `next` is read from window.location inside the effect rather than useSearchParams,
 * which would force the whole form behind a Suspense fallback.
 */
export function GuestRedirect() {
  const status = useAppSelector((state) => state.session.status);
  const router = useRouter();

  useEffect(() => {
    if (status !== "signedIn") return;
    router.replace(safeNextPath(new URLSearchParams(window.location.search).get("next")));
  }, [status, router]);

  return null;
}
