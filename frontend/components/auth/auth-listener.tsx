"use client";

import { useQueryClient } from "@tanstack/react-query";
import { onAuthStateChanged } from "firebase/auth";
import { useEffect, useRef } from "react";

import { getFirebaseAuth } from "@/lib/firebase/client";
import { useAppDispatch } from "@/lib/store";
import { signedIn, signedOut, toSessionUser } from "@/lib/store/session-slice";

/** Mirrors Firebase's auth state into Redux, and drops cached API data whenever the user changes. */
export function AuthListener() {
  const dispatch = useAppDispatch();
  const queryClient = useQueryClient();
  const lastUid = useRef<string | null | undefined>(undefined);

  useEffect(
    () =>
      onAuthStateChanged(getFirebaseAuth(), (user) => {
        const uid = user?.uid ?? null;
        // One user's courses must never show for the next: clear on sign-out and on account switch.
        if (lastUid.current !== undefined && lastUid.current !== uid) queryClient.clear();
        lastUid.current = uid;
        dispatch(user ? signedIn(toSessionUser(user)) : signedOut());
      }),
    [dispatch, queryClient],
  );

  return null;
}
