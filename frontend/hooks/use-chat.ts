"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useStore } from "react-redux";

import {
  streamChat,
  StreamCutOffError,
  StreamFailedError,
  type ChatRequest,
  type StreamHandlers,
} from "@/lib/api/chat-stream";
import { conversationsApi } from "@/lib/api/courses";
import { describeError } from "@/lib/api/errors";
import { queryKeys } from "@/lib/query/keys";
import type { AppStore } from "@/lib/store";
import {
  sourcesReceived,
  streamFailed,
  streamFinished,
  streamStarted,
  streamStopped,
  tokensAppended,
} from "@/lib/store/chat-slice";

export function useConversation(id: string | null) {
  return useQuery({
    queryKey: queryKeys.conversations.detail(id ?? ""),
    queryFn: ({ signal }) => conversationsApi.get(id!, signal),
    enabled: id !== null,
  });
}

/** One answer streams at a time, app-wide; this is how Stop reaches it. Browser-only module state. */
let current: AbortController | null = null;

export function stopStream() {
  current?.abort();
}

function isAbort(error: unknown) {
  return error instanceof DOMException && error.name === "AbortError";
}

function streamErrorMessage(error: unknown): string {
  if (error instanceof StreamFailedError || error instanceof StreamCutOffError) return error.message;
  return describeError(error).description;
}

/** What streamChat needs; swapped in tests. */
export type StreamFn = (request: ChatRequest, handlers: StreamHandlers, signal?: AbortSignal) => Promise<void>;

/**
 * Ask a question in a course (and conversation, if continuing one). The answer streams into Redux;
 * tokens are batched per animation frame so a fast model doesn't re-render the page for every word.
 */
export function useSendMessage(stream: StreamFn = streamChat) {
  const store = useStore() as AppStore;
  const queryClient = useQueryClient();

  return async function send({
    question,
    courseId,
    conversationId,
    baseCount,
  }: {
    question: string;
    courseId: string;
    conversationId: string | null;
    baseCount: number;
  }) {
    if (store.getState().chat.stream.status === "streaming") return;
    const { dispatch } = store;
    const controller = new AbortController();
    current = controller;
    dispatch(streamStarted({ courseId, conversationId, baseCount, question }));

    let buffer = "";
    let frame = 0;
    const flush = () => {
      if (frame) cancelAnimationFrame(frame);
      frame = 0;
      if (buffer) dispatch(tokensAppended(buffer));
      buffer = "";
    };

    try {
      await stream(
        { message: question, courseId, ...(conversationId ? { conversationId } : {}) },
        {
          onToken: (text) => {
            buffer += text;
            if (!frame) frame = requestAnimationFrame(flush);
          },
          onSources: (sources) => {
            flush();
            dispatch(sourcesReceived(sources));
          },
          onDone: (done) => {
            flush();
            dispatch(streamFinished(done));
            // The saved exchange replaces the streamed one once this refetch lands.
            void queryClient.invalidateQueries({ queryKey: queryKeys.conversations.all });
            void queryClient.invalidateQueries({ queryKey: queryKeys.feedbackStatus }); // a finished chat may be the third
            void queryClient.invalidateQueries({ queryKey: queryKeys.courses.all });
          },
        },
        controller.signal,
      );
    } catch (error) {
      flush();
      if (isAbort(error)) dispatch(streamStopped());
      else dispatch(streamFailed(streamErrorMessage(error)));
    } finally {
      if (current === controller) current = null;
      // The question was counted against today's allowance (or given back if it failed): show the new count.
      void queryClient.invalidateQueries({ queryKey: queryKeys.usage });
    }
  };
}
