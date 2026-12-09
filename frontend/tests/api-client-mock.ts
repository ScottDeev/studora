import { createApiClient } from "@/lib/api/http";

/** The app's API client pointed at MSW. Use with: vi.mock("@/lib/api/client", () => import("./api-client-mock")); */
export const API = "http://api.test/api/v1";

export const api = createApiClient({
  baseUrl: () => API,
  getToken: async () => "test-token",
  onUnauthorized: () => {},
});
