import { combineReducers, configureStore } from "@reduxjs/toolkit";
import { useDispatch, useSelector } from "react-redux";

import { chatSlice } from "./chat-slice";
import { flashcardsSlice } from "./flashcards-slice";
import { outlineSlice } from "./outline-slice";
import { quizSlice } from "./quiz-slice";
import { sessionSlice } from "./session-slice";
import { uiSlice } from "./ui-slice";
import { uploadsSlice } from "./uploads-slice";

// Combined once at import. combineReducers probes each reducer with a random action type,
// and a random value during render makes Next's prerender fail. The reducer is pure, so
// sharing it is safe; the store itself is still created per request.
const rootReducer = combineReducers({
  chat: chatSlice.reducer,
  flashcards: flashcardsSlice.reducer,
  outline: outlineSlice.reducer,
  quiz: quizSlice.reducer,
  session: sessionSlice.reducer,
  ui: uiSlice.reducer,
  uploads: uploadsSlice.reducer,
});

export type RootState = ReturnType<typeof rootReducer>;

/** A new store per browser session (created in StoreProvider), never a module-level singleton shared across requests. */
export function makeStore(preloadedState?: Partial<RootState>) {
  return configureStore({ reducer: rootReducer, preloadedState });
}

export type AppStore = ReturnType<typeof makeStore>;
export type AppDispatch = AppStore["dispatch"];

export const useAppDispatch = useDispatch.withTypes<AppDispatch>();
export const useAppSelector = useSelector.withTypes<RootState>();
