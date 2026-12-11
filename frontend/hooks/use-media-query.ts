"use client";

import { useSyncExternalStore } from "react";

/** Whether a media query matches; false on the server. For layout that CSS alone can't switch (panel vs sheet). */
export function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const list = window.matchMedia(query);
      list.addEventListener("change", onChange);
      return () => list.removeEventListener("change", onChange);
    },
    () => window.matchMedia(query).matches,
    () => false,
  );
}
