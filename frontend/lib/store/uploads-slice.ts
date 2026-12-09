import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

/**
 * Uploads still in the browser: queued, sending, or failed before the API accepted them.
 * Once the API accepts a file it becomes a document (server state, TanStack Query) and leaves this list.
 * Kept in Redux, not a component, so uploads carry on while the user moves around the app.
 */
export type Upload = {
  id: string;
  courseId: string;
  fileName: string;
  fileSize: number;
  status: "queued" | "uploading" | "failed";
  /** 0 to 100, whole numbers: enough for a progress bar, and fewer re-renders. */
  progress: number;
  error: string | null;
};

export type UploadsState = { items: Upload[] };

const initialState: UploadsState = { items: [] };

function find(state: UploadsState, id: string) {
  return state.items.find((item) => item.id === id);
}

export const uploadsSlice = createSlice({
  name: "uploads",
  initialState,
  reducers: {
    queued(state, action: PayloadAction<Omit<Upload, "status" | "progress" | "error">[]>) {
      state.items.push(
        ...action.payload.map((item) => ({ ...item, status: "queued" as const, progress: 0, error: null })),
      );
    },
    started(state, action: PayloadAction<string>) {
      const item = find(state, action.payload);
      if (item) Object.assign(item, { status: "uploading", progress: 0, error: null });
    },
    progressed(state, action: PayloadAction<{ id: string; progress: number }>) {
      const item = find(state, action.payload.id);
      if (item) item.progress = action.payload.progress;
    },
    failed(state, action: PayloadAction<{ id: string; error: string }>) {
      const item = find(state, action.payload.id);
      if (item) Object.assign(item, { status: "failed", error: action.payload.error });
    },
    requeued(state, action: PayloadAction<string>) {
      const item = find(state, action.payload);
      if (item) Object.assign(item, { status: "queued", progress: 0, error: null });
    },
    removed(state, action: PayloadAction<string>) {
      state.items = state.items.filter((item) => item.id !== action.payload);
    },
  },
});

export const { queued, started, progressed, failed, requeued, removed } = uploadsSlice.actions;
