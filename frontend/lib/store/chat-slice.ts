import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

import type { DoneEvent, Source } from "@/lib/api/schemas";

/**
 * The answer being streamed right now, and which citation the source panel shows.
 * Client state: once an answer is saved, the API's copy (TanStack Query) replaces the streamed one.
 */
export type StreamStatus = "idle" | "streaming" | "done" | "stopped" | "error";

export type ChatState = {
  stream: {
    status: StreamStatus;
    courseId: string | null;
    /** The conversation the question was asked in; null for a new one. */
    conversationId: string | null;
    /** Messages already saved when it started: the streamed turn hides once the saved list grows past this. */
    baseCount: number;
    question: string;
    answer: string;
    sources: Source[];
    done: DoneEvent | null;
    error: string | null;
  };
  /** The citation open in the right-hand panel. */
  focusedSource: Source | null;
};

const idleStream: ChatState["stream"] = {
  status: "idle",
  courseId: null,
  conversationId: null,
  baseCount: 0,
  question: "",
  answer: "",
  sources: [],
  done: null,
  error: null,
};

const initialState: ChatState = { stream: idleStream, focusedSource: null };

export const chatSlice = createSlice({
  name: "chat",
  initialState,
  reducers: {
    streamStarted(
      state,
      action: PayloadAction<{ courseId: string; conversationId: string | null; baseCount: number; question: string }>,
    ) {
      state.stream = { ...idleStream, ...action.payload, status: "streaming" };
    },
    /** Called once per animation frame with the tokens that arrived since the last one. */
    tokensAppended(state, action: PayloadAction<string>) {
      state.stream.answer += action.payload;
    },
    sourcesReceived(state, action: PayloadAction<Source[]>) {
      state.stream.sources = action.payload;
    },
    streamFinished(state, action: PayloadAction<DoneEvent>) {
      state.stream.status = "done";
      state.stream.done = action.payload;
    },
    streamStopped(state) {
      state.stream.status = "stopped";
    },
    streamFailed(state, action: PayloadAction<string>) {
      state.stream.status = "error";
      state.stream.error = action.payload;
    },
    streamCleared(state) {
      state.stream = idleStream;
    },
    sourceFocused(state, action: PayloadAction<Source>) {
      state.focusedSource = action.payload;
    },
    sourceClosed(state) {
      state.focusedSource = null;
    },
  },
});

export const {
  streamStarted,
  tokensAppended,
  sourcesReceived,
  streamFinished,
  streamStopped,
  streamFailed,
  streamCleared,
  sourceFocused,
  sourceClosed,
} = chatSlice.actions;
