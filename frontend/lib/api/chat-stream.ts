import { createParser } from "eventsource-parser";
import { z } from "zod";

import { publicEnv } from "@/lib/env";
import { getIdToken, signOut } from "@/lib/firebase/auth";

import { ApiError, readDetail, UNREACHABLE } from "./http";
import { doneEventSchema, sourceSchema, type DoneEvent, type Source } from "./schemas";

export type ChatRequest = { message: string; courseId: string; conversationId?: string };

export type StreamHandlers = {
  onToken: (text: string) => void;
  onSources: (sources: Source[]) => void;
  onDone: (done: DoneEvent) => void;
};

/** The model failed mid-answer (the API's `error` event). Its own message is generic; we show ours. */
export class StreamFailedError extends Error {
  constructor() {
    super("Studora couldn't finish this answer. Try again.");
    this.name = "StreamFailedError";
  }
}

/** The connection closed before `done` or `error`: the answer was cut off. */
export class StreamCutOffError extends Error {
  constructor() {
    super("The answer was cut off. Check your connection and try again.");
    this.name = "StreamCutOffError";
  }
}

const tokenSchema = z.object({ content: z.string() });
const sourcesSchema = z.object({ sources: z.array(sourceSchema) });

/**
 * POST /chat/stream and read its Server-Sent Events: token…, sources, done (or error).
 * fetch, not EventSource: EventSource can only GET and can't send the Authorization header.
 * Resolves after `done`; rejects with ApiError (refused before streaming), StreamFailedError,
 * StreamCutOffError, or an AbortError when `signal` stops it.
 */
export async function streamChat(request: ChatRequest, handlers: StreamHandlers, signal?: AbortSignal) {
  const url = `${publicEnv().apiUrl}/chat/stream`;
  const send = async (force: boolean) => {
    const token = await getIdToken(force);
    const headers: Record<string, string> = { "Content-Type": "application/json", Accept: "text/event-stream" };
    if (token) headers.Authorization = `Bearer ${token}`;
    try {
      return await fetch(url, { method: "POST", headers, body: JSON.stringify(request), signal });
    } catch (error) {
      if (signal?.aborted) throw error;
      throw new ApiError(0, UNREACHABLE);
    }
  };

  let response = await send(false);
  if (response.status === 401) {
    response = await send(true);
    if (response.status === 401) await signOut();
  }
  // Access and validation are checked before the stream starts, so they arrive as plain JSON errors.
  if (!response.ok || !response.body) throw new ApiError(response.status, await readDetail(response));

  let finished = false;
  let failed = false;
  const parser = createParser({
    onEvent: ({ event, data }) => {
      if (finished || failed) return;
      const json: unknown = JSON.parse(data);
      switch (event) {
        case "token":
          handlers.onToken(tokenSchema.parse(json).content);
          break;
        case "sources":
          handlers.onSources(sourcesSchema.parse(json).sources);
          break;
        case "done":
          finished = true;
          handlers.onDone(doneEventSchema.parse(json));
          break;
        case "error":
          failed = true;
          break;
      }
    },
  });

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  try {
    while (!finished && !failed) {
      const { value, done } = await reader.read();
      if (done) break;
      parser.feed(value);
    }
  } finally {
    reader.releaseLock();
  }

  if (failed) throw new StreamFailedError();
  if (!finished) throw new StreamCutOffError();
}
