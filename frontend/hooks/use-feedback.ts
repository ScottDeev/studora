"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { feedbackStatusSchema, type FeedbackInput, type FeedbackStatus } from "@/lib/api/feedback";
import { queryKeys } from "@/lib/query/keys";
import { useAppSelector } from "@/lib/store";

/** Whether to ask this user for feedback. Refreshed after each finished chat (see useChat). */
export function useFeedbackStatus() {
  const signedIn = useAppSelector((state) => state.session.status === "signedIn");
  return useQuery({
    queryKey: queryKeys.feedbackStatus,
    queryFn: ({ signal }) => api.get("/feedback/status", feedbackStatusSchema, signal),
    enabled: signedIn,
    staleTime: Infinity, // only a finished chat or an answer changes it, and both say so
  });
}

/** Stop asking at once, before the API confirms: the prompt shouldn't linger after "Not now" or an answer. */
function useStopAsking() {
  const queryClient = useQueryClient();
  return () => queryClient.setQueryData<FeedbackStatus>(queryKeys.feedbackStatus, { shouldAsk: false });
}

/** Tell the API the prompt was shown or dismissed. Best effort: a lost event only means we may ask once more. */
export function useRecordPrompt() {
  const stopAsking = useStopAsking();
  return useMutation({
    mutationFn: (event: "shown" | "dismissed") => api.post("/feedback/prompt", { event }),
    onMutate: (event) => {
      if (event === "dismissed") stopAsking();
    },
  });
}

export function useSubmitFeedback() {
  const stopAsking = useStopAsking();
  return useMutation({
    mutationFn: (input: FeedbackInput) => api.post("/feedback", input),
    onSuccess: stopAsking,
  });
}
