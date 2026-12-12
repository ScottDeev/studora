"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { usageSchema, type Usage, type UsageAction } from "@/lib/api/me";
import { queryKeys } from "@/lib/query/keys";
import { useAppSelector } from "@/lib/store";

/** Today's allowances. Refreshed after every limited action (see useRefreshUsage), so counts stay current. */
export function useUsage() {
  const signedIn = useAppSelector((state) => state.session.status === "signedIn");
  return useQuery({
    queryKey: queryKeys.usage,
    queryFn: ({ signal }) => api.get("/me/usage", usageSchema, signal),
    enabled: signedIn,
  });
}

/** Ask for the counts again: after a question, a study set or an upload, whether it succeeded or was given back. */
export function useRefreshUsage() {
  const queryClient = useQueryClient();
  return () => void queryClient.invalidateQueries({ queryKey: queryKeys.usage });
}

/** How many of an allowance are left today, or null while unknown. */
export function remaining(usage: Usage | undefined, action: UsageAction): number | null {
  const allowance = usage?.allowances[action];
  return allowance ? Math.max(0, allowance.limit - allowance.used) : null;
}

/** "00:00" in the user's own time zone: when allowances reset (midnight UTC). */
export function resetTime(usage: Usage): string {
  return new Date(usage.resetsAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}
