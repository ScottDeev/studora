import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

/**
 * Which outline the Outline tab shows, per course. The outlines themselves are server state (saved by the
 * API, cached by React Query); only this choice lives here, so switching to chat and back keeps it.
 *
 * Not set: the whole-course outline if one is saved, otherwise the list. null: the list. An id: that outline.
 */
export type OutlineState = {
  shown: Record<string, string | null>;
};

const initialState: OutlineState = { shown: {} };

export const outlineSlice = createSlice({
  name: "outline",
  initialState,
  reducers: {
    outlineShown(state, action: PayloadAction<{ courseId: string; outlineId: string | null }>) {
      state.shown[action.payload.courseId] = action.payload.outlineId;
    },
  },
});

export const { outlineShown } = outlineSlice.actions;
