"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { loginHref } from "@/lib/auth/next-path";
import { useAppSelector } from "@/lib/store";

/**
 * Shows its children only to a signed-in user and sends everyone else to sign in.
 * A UX guard only: the API verifies the token on every request and is the real gate.
 */
export function AuthGate({ children, fallback }: { children: ReactNode; fallback: ReactNode }) {
  const status = useAppSelector((state) => state.session.status);
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (status === "signedOut") router.replace(loginHref(pathname));
  }, [status, pathname, router]);

  return status === "signedIn" ? children : fallback;
}
