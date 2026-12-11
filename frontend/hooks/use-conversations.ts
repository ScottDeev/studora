"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { conversationsApi } from "@/lib/api/courses";
import { describeError } from "@/lib/api/errors";
import type { Conversation } from "@/lib/api/schemas";
import { queryKeys } from "@/lib/query/keys";

function recentFirst(conversations: Conversation[]): Conversation[] {
  return conversations.toSorted((a, b) => b.updatedAt.localeCompare(a.updatedAt));
}

/** One course's conversations, the one most recently added to first. */
export function useConversations(courseId: string) {
  return useQuery({
    queryKey: queryKeys.conversations.list(courseId),
    queryFn: ({ signal }) => conversationsApi.list(courseId, signal),
    select: recentFirst,
  });
}

/** Removes the conversation from the list at once and restores it if the API refuses. */
export function useDeleteConversation(courseId: string) {
  const queryClient = useQueryClient();
  const listKey = queryKeys.conversations.list(courseId);
  return useMutation({
    mutationFn: (conversation: Conversation) => conversationsApi.remove(conversation.id),
    onMutate: async (conversation) => {
      await queryClient.cancelQueries({ queryKey: listKey });
      const previous = queryClient.getQueryData<Conversation[]>(listKey);
      queryClient.setQueryData<Conversation[]>(listKey, (old) => old?.filter((item) => item.id !== conversation.id));
      return { previous };
    },
    onError: (error, _conversation, context) => {
      if (context?.previous) queryClient.setQueryData(listKey, context.previous);
      toast.error("Couldn't delete the chat", { description: describeError(error).description });
    },
    onSuccess: (_data, conversation) => {
      queryClient.removeQueries({ queryKey: queryKeys.conversations.detail(conversation.id) });
      toast.success("Chat deleted");
    },
    // The dashboard's per-course counts come from the full conversation list, so refresh every list.
    onSettled: () => queryClient.invalidateQueries({ queryKey: queryKeys.conversations.all }),
  });
}
