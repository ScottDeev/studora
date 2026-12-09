"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { meSchema } from "@/lib/api/me";
import { queryKeys } from "@/lib/query/keys";
import { useAppSelector } from "@/lib/store";

export function useMe() {
  const signedIn = useAppSelector((state) => state.session.status === "signedIn");
  return useQuery({
    queryKey: queryKeys.me,
    queryFn: ({ signal }) => api.get("/me", meSchema, signal),
    enabled: signedIn,
  });
}
