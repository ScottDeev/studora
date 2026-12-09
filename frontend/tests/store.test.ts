import { describe, expect, it } from "vitest";

import { makeStore } from "@/lib/store";
import { setSidebarOpen, toggleSidebar } from "@/lib/store/ui-slice";

describe("ui slice", () => {
  it("starts with the sidebar open and toggles it", () => {
    const store = makeStore();
    expect(store.getState().ui.sidebarOpen).toBe(true);
    store.dispatch(toggleSidebar());
    expect(store.getState().ui.sidebarOpen).toBe(false);
    store.dispatch(setSidebarOpen(true));
    expect(store.getState().ui.sidebarOpen).toBe(true);
  });

  it("gives every session its own store", () => {
    const first = makeStore();
    first.dispatch(toggleSidebar());
    expect(makeStore().getState().ui.sidebarOpen).toBe(true);
  });
});
