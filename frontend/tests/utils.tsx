import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { setupServer } from "msw/node";
import type { ReactNode } from "react";
import { Provider } from "react-redux";
import { afterAll, afterEach, beforeAll } from "vitest";

import type { Course } from "@/lib/api/schemas";
import { TooltipProvider } from "@/components/ui/tooltip";
import { makeStore, type RootState } from "@/lib/store";

export { API } from "./api-client-mock";

/** An MSW server for one test file; every request must have a handler. */
export function setupMswServer() {
  const server = setupServer();
  beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
  afterEach(() => server.resetHandlers());
  afterAll(() => server.close());
  return server;
}

export function testQueryClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
}

export const signedInState: Partial<RootState> = {
  session: { status: "signedIn", user: { uid: "u1", email: "ada@uni.edu", displayName: "Ada", photoURL: null } },
};

export function renderWithProviders(ui: ReactNode, preloadedState: Partial<RootState> = signedInState) {
  const store = makeStore(preloadedState);
  const queryClient = testQueryClient();
  const result = render(
    <Provider store={store}>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider>{ui}</TooltipProvider>
      </QueryClientProvider>
    </Provider>,
  );
  return { ...result, store, queryClient };
}

export function course(overrides: Partial<Course> = {}): Course {
  return {
    id: "c1",
    title: "Biology 101",
    description: "Cells and genetics",
    createdAt: "2026-12-01T10:00:00Z",
    updatedAt: "2026-12-01T10:00:00Z",
    ...overrides,
  };
}
