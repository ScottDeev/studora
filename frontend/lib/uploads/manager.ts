import type { QueryClient } from "@tanstack/react-query";

import { describeError } from "@/lib/api/errors";
import type { StudyDocument } from "@/lib/api/schemas";
import type { UploadOptions } from "@/lib/api/upload";
import { queryKeys } from "@/lib/query/keys";
import type { AppDispatch, RootState } from "@/lib/store";
import { failed, progressed, queued, removed, requeued, started } from "@/lib/store/uploads-slice";

import { rejectReason } from "./validate";

/** Enough to keep the connection busy without one big file starving the rest. */
export const MAX_PARALLEL = 3;

export type UploadManagerDeps = {
  dispatch: AppDispatch;
  getState: () => RootState;
  queryClient: QueryClient;
  upload: (options: UploadOptions) => Promise<StudyDocument>;
  newId?: () => string;
};

export type UploadManager = ReturnType<typeof createUploadManager>;

/**
 * Runs the upload queue. Redux holds what the UI shows (name, progress, error); the File objects
 * and abort controllers live here, because they aren't serializable.
 */
export function createUploadManager({
  dispatch,
  getState,
  queryClient,
  upload,
  newId = () => crypto.randomUUID(),
}: UploadManagerDeps) {
  const files = new Map<string, File>();
  const controllers = new Map<string, AbortController>();

  const items = () => getState().uploads.items;

  function pump() {
    while (controllers.size < MAX_PARALLEL) {
      const next = items().find((item) => item.status === "queued");
      if (!next) return;
      void start(next.id, next.courseId);
    }
  }

  async function start(id: string, courseId: string) {
    const file = files.get(id);
    if (!file) return dispatch(removed(id));
    const controller = new AbortController();
    controllers.set(id, controller);
    dispatch(started(id));

    let lastPercent = 0;
    try {
      const document = await upload({
        courseId,
        file,
        signal: controller.signal,
        onProgress: (fraction) => {
          const percent = Math.round(fraction * 100);
          if (percent !== lastPercent) dispatch(progressed({ id, progress: (lastPercent = percent) }));
        },
      });
      files.delete(id);
      dispatch(removed(id));
      // Show it at once (status "pending"); the list then polls until processing finishes.
      queryClient.setQueryData<StudyDocument[]>(queryKeys.documents.list(courseId), (old) =>
        old ? [document, ...old.filter((item) => item.id !== document.id)] : old,
      );
      void queryClient.invalidateQueries({ queryKey: queryKeys.documents.all });
      void queryClient.invalidateQueries({ queryKey: queryKeys.usage });
    } catch (error) {
      if (controller.signal.aborted) {
        files.delete(id);
        dispatch(removed(id));
      } else {
        dispatch(failed({ id, error: describeError(error).description }));
      }
    } finally {
      controllers.delete(id);
      pump();
    }
  }

  return {
    /** Queue files for a course. Returns the reasons for any files refused before upload. */
    add(courseId: string, incoming: File[]): string[] {
      const rejected: string[] = [];
      const accepted: { id: string; courseId: string; fileName: string; fileSize: number }[] = [];
      for (const file of incoming) {
        const reason = rejectReason(file);
        if (reason) {
          rejected.push(reason);
          continue;
        }
        const id = newId();
        files.set(id, file);
        accepted.push({ id, courseId, fileName: file.name, fileSize: file.size });
      }
      if (accepted.length) {
        dispatch(queued(accepted));
        pump();
      }
      return rejected;
    },

    /** Stop an upload in flight, or drop a queued or failed one. */
    cancel(id: string) {
      const controller = controllers.get(id);
      if (controller) return controller.abort(); // start() cleans up
      files.delete(id);
      dispatch(removed(id));
    },

    /** On sign-out: nothing of one user's should keep uploading under the next. */
    cancelAll() {
      for (const item of items()) this.cancel(item.id);
    },

    retry(id: string) {
      if (!files.has(id)) return dispatch(removed(id));
      dispatch(requeued(id));
      pump();
    },

    get busy() {
      return controllers.size > 0 || items().some((item) => item.status === "queued");
    },
  };
}
