"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { watchUser } from "@/lib/firebase/auth";
import { useAppDispatch } from "@/lib/store";
import { signedIn, signedOut } from "@/lib/store/session-slice";

/** Mirrors the auth state (Firebase's, or demo mode's) into Redux, and drops cached API data whenever the user changes. */
export function AuthListener() {
  const dispatch = useAppDispatch();
  const queryClient = useQueryClient();
  const lastUid = useRef<string | null | undefined>(undefined);

  useEffect(
    () =>
      watchUser((user) => {
        const uid = user?.uid ?? null;
        // One user's courses must never show for the next: clear on sign-out and on account switch.
        if (lastUid.current !== undefined && lastUid.current !== uid) queryClient.clear();
        lastUid.current = uid;
        dispatch(user ? signedIn(user) : signedOut());
      }),
    [dispatch, queryClient],
  );

  return null;
}
