"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { describeError } from "@/lib/api/errors";
import { learningToolsApi } from "@/lib/api/learning-tools";
import type { Outline, StudyDocument } from "@/lib/api/schemas";
import { queryKeys } from "@/lib/query/keys";

/** A course's saved outlines, newest first (the API's order). */
export function useOutlines(courseId: string) {
  return useQuery({
    queryKey: queryKeys.outlines.list(courseId),
    queryFn: ({ signal }) => learningToolsApi.outlines(courseId, signal),
  });
}

/** Put a just-made outline at the top of the saved list, in place of the one it replaced (same id). */
export function useRememberOutline(courseId: string) {
  const queryClient = useQueryClient();
  return (outline: Outline) =>
    queryClient.setQueryData<Outline[]>(queryKeys.outlines.list(courseId), (old) => [
      outline,
      ...(old ?? []).filter((item) => item.id !== outline.id),
    ]);
}

/** Removes the outline from the list at once and restores it if the API refuses. */
export function useDeleteOutline(courseId: string) {
  const queryClient = useQueryClient();
  const listKey = queryKeys.outlines.list(courseId);
  return useMutation({
    mutationFn: (outline: Outline) => learningToolsApi.removeOutline(outline.id),
    onMutate: async (outline) => {
      await queryClient.cancelQueries({ queryKey: listKey });
      const previous = queryClient.getQueryData<Outline[]>(listKey);
      queryClient.setQueryData<Outline[]>(listKey, (old) => old?.filter((item) => item.id !== outline.id));
      return { previous };
    },
    onError: (error, _outline, context) => {
      if (context?.previous) queryClient.setQueryData(listKey, context.previous);
      toast.error("Couldn't delete the outline", { description: describeError(error).description });
    },
    onSuccess: () => toast.success("Outline deleted"),
    onSettled: () => queryClient.invalidateQueries({ queryKey: listKey }),
  });
}

/** How the course's ready documents differ from those the outline was made from; null until documents load. */
export function changesSince(outline: Outline, documents: StudyDocument[] | undefined) {
  if (!documents) return null;
  const ready = documents.filter((d) => d.processingStatus === "completed").map((d) => d.id);
  const added = ready.filter((id) => !outline.documentIds.includes(id)).length;
  const removed = outline.documentIds.filter((id) => !ready.includes(id)).length;
  return added || removed ? { added, removed } : null;
}

/** "Whole course" or the topic, as an outline is named in lists. */
export function outlineName(outline: Outline): string {
  return outline.topic ?? "Whole course";
}
