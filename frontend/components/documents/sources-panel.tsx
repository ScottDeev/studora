"use client";

import { shallowEqual } from "react-redux";
import { toast } from "sonner";

import { DocumentRow, UploadRow } from "@/components/documents/document-rows";
import { Dropzone } from "@/components/documents/dropzone";
import { useUploadManager } from "@/components/documents/upload-provider";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useDocuments } from "@/hooks/use-documents";
import { describeError } from "@/lib/api/errors";
import { useAppSelector } from "@/lib/store";

/** Hand files to the upload queue; explain any it refuses. */
export function useAddFiles(courseId: string) {
  const manager = useUploadManager();
  return (files: File[]) => {
    for (const reason of manager.add(courseId, files)) toast.error("Can't upload that file", { description: reason });
  };
}

export function useCourseUploads(courseId: string) {
  // filter() makes a new array each time; shallowEqual stops that re-rendering on every store change.
  return useAppSelector((state) => state.uploads.items.filter((item) => item.courseId === courseId), shallowEqual);
}

/** The left rail: a drop zone, uploads in flight, then the course's documents with live status. */
export function SourcesPanel({ courseId }: { courseId: string }) {
  const documents = useDocuments(courseId);
  const uploads = useCourseUploads(courseId);
  const addFiles = useAddFiles(courseId);
  const total = (documents.data?.length ?? 0) + uploads.length;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex items-center justify-between px-4 pt-4 pb-3">
        <h2 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Sources</h2>
        {total > 0 && <span className="text-xs text-muted-foreground tabular-nums">{total}</span>}
      </div>

      <div className="px-4 pb-3">
        <Dropzone onFiles={addFiles} />
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-4">
        {documents.isPending && (
          <ul aria-busy aria-label="Loading documents" className="flex flex-col gap-3 px-2 pt-2">
            {[0, 1, 2].map((index) => (
              <li key={index} className="flex gap-3">
                <Skeleton className="size-4 rounded-full" />
                <div className="flex flex-1 flex-col gap-1.5">
                  <Skeleton className="h-3.5 w-3/4" />
                  <Skeleton className="h-3 w-1/2" />
                </div>
              </li>
            ))}
          </ul>
        )}

        {documents.isError && (
          <div className="flex flex-col items-start gap-2 px-2 pt-2 text-sm">
            <p className="text-destructive">{describeError(documents.error).description}</p>
            <Button variant="outline" size="sm" onClick={() => documents.refetch()}>
              Try again
            </Button>
          </div>
        )}

        {(uploads.length > 0 || !!documents.data?.length) && (
          <ul className="flex flex-col gap-0.5" aria-label="Documents">
            {uploads.map((upload) => (
              <UploadRow key={upload.id} upload={upload} />
            ))}
            {documents.data?.map((document) => (
              <DocumentRow key={document.id} document={document} courseId={courseId} />
            ))}
          </ul>
        )}

        {documents.isSuccess && total === 0 && (
          <p className="px-2 pt-1 text-sm text-muted-foreground">
            No PDFs yet. Answers only come from what you add here.
          </p>
        )}
      </div>
    </div>
  );
}
