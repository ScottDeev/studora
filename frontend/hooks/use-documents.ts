"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { toast } from "sonner";

import { documentsApi, pollWhileProcessing } from "@/lib/api/courses";
import { describeError } from "@/lib/api/errors";
import type { ProcessingStatus, StudyDocument } from "@/lib/api/schemas";
import { queryKeys } from "@/lib/query/keys";

function newestFirst(documents: StudyDocument[]): StudyDocument[] {
  return documents.toSorted((a, b) => b.createdAt.localeCompare(a.createdAt));
}

/** One course's documents, polled every 2 s while any is still pending or processing. */
export function useDocuments(courseId: string) {
  return useQuery({
    queryKey: queryKeys.documents.list(courseId),
    queryFn: ({ signal }) => documentsApi.list(courseId, signal),
    select: newestFirst,
    refetchInterval: (query) => pollWhileProcessing(query.state.data),
  });
}

/** A toast when a document finishes processing, ready or failed. Only for changes seen while watching, not on first load. */
export function useProcessingToasts(documents: StudyDocument[] | undefined) {
  const seen = useRef<Map<string, ProcessingStatus> | null>(null);

  useEffect(() => {
    if (!documents) return;
    const previous = seen.current;
    seen.current = new Map(documents.map((document) => [document.id, document.processingStatus]));
    if (!previous) return;
    for (const document of documents) {
      const before = previous.get(document.id);
      if (before === document.processingStatus) continue;
      // A brand-new document counts as "was in progress": the upload just added it.
      const wasInProgress = before === undefined || before === "pending" || before === "processing";
      if (!wasInProgress) continue;
      if (document.processingStatus === "completed") {
        toast.success(`${document.fileName} is ready`, { description: "You can ask questions about it now." });
      } else if (document.processingStatus === "failed") {
        toast.error(`Couldn't process ${document.fileName}`, { description: document.error ?? undefined });
      }
    }
  }, [documents]);
}

/** Removes the document from the list at once and restores it if the API refuses. */
export function useDeleteDocument(courseId: string) {
  const queryClient = useQueryClient();
  const listKey = queryKeys.documents.list(courseId);
  return useMutation({
    mutationFn: (document: StudyDocument) => documentsApi.remove(document.id),
    onMutate: async (document) => {
      await queryClient.cancelQueries({ queryKey: listKey });
      const previous = queryClient.getQueryData<StudyDocument[]>(listKey);
      queryClient.setQueryData<StudyDocument[]>(listKey, (old) => old?.filter((item) => item.id !== document.id));
      return { previous };
    },
    onError: (error, document, context) => {
      if (context?.previous) queryClient.setQueryData(listKey, context.previous);
      toast.error(`Couldn't delete ${document.fileName}`, { description: describeError(error).description });
    },
    onSuccess: (_data, document) => toast.success(`Deleted ${document.fileName}`),
    onSettled: () => queryClient.invalidateQueries({ queryKey: queryKeys.documents.all }),
  });
}
