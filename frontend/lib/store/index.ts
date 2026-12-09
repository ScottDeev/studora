import { combineReducers, configureStore } from "@reduxjs/toolkit";
import { useDispatch, useSelector } from "react-redux";

import { uiSlice } from "./ui-slice";

// Combined once at import. combineReducers probes each reducer with a random action type,
// and a random value during render makes Next's prerender fail. The reducer is pure, so
// sharing it is safe; the store itself is still created per request.
const rootReducer = combineReducers({
  ui: uiSlice.reducer,
});

/** A new store per browser session (created in StoreProvider), never a module-level singleton shared across requests. */
export function makeStore() {
  return configureStore({ reducer: rootReducer });
}

export type AppStore = ReturnType<typeof makeStore>;
export type RootState = ReturnType<typeof rootReducer>;
export type AppDispatch = AppStore["dispatch"];

export const useAppDispatch = useDispatch.withTypes<AppDispatch>();
export const useAppSelector = useSelector.withTypes<RootState>();
