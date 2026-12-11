import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

/** Client-only UI state. Server data (courses, documents, messages) never goes here: TanStack Query owns it. */
export type UiState = {
  sidebarOpen: boolean;
  /** The ⌘K palette. */
  commandOpen: boolean;
  /** The new-course dialog, opened from the dashboard or the palette. */
  createCourseOpen: boolean;
  /** Which list the course rail shows; shared by the docked rail and the mobile sheet. */
  railTab: RailTab;
};

export type RailTab = "chats" | "sources";

const initialState: UiState = { sidebarOpen: true, commandOpen: false, createCourseOpen: false, railTab: "chats" };

export const uiSlice = createSlice({
  name: "ui",
  initialState,
  reducers: {
    toggleSidebar(state) {
      state.sidebarOpen = !state.sidebarOpen;
    },
    setSidebarOpen(state, action: PayloadAction<boolean>) {
      state.sidebarOpen = action.payload;
    },
    setCommandOpen(state, action: PayloadAction<boolean>) {
      state.commandOpen = action.payload;
    },
    toggleCommand(state) {
      state.commandOpen = !state.commandOpen;
    },
    setCreateCourseOpen(state, action: PayloadAction<boolean>) {
      state.createCourseOpen = action.payload;
      if (action.payload) state.commandOpen = false; // the palette hands over to the dialog
    },
    setRailTab(state, action: PayloadAction<RailTab>) {
      state.railTab = action.payload;
    },
  },
});

export const { toggleSidebar, setSidebarOpen, setCommandOpen, toggleCommand, setCreateCourseOpen, setRailTab } =
  uiSlice.actions;
