import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { z } from "zod";

import { ApiError, createApiClient, UNREACHABLE, type ApiClientOptions } from "@/lib/api/http";

const BASE = "http://api.test/api/v1";
const server = setupServer();

beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

function client(getToken = vi.fn<ApiClientOptions["getToken"]>(async (force) => (force ? "fresh" : "cached"))) {
  const onUnauthorized = vi.fn();
  return { api: createApiClient({ baseUrl: () => BASE, getToken, onUnauthorized }), getToken, onUnauthorized };
}

const meSchema = z.object({ id: z.string() });

describe("api client", () => {
  it("sends the cached token as a bearer and parses the response", async () => {
    server.use(
      http.get(`${BASE}/me`, ({ request }) => HttpResponse.json({ id: request.headers.get("Authorization") })),
    );
    const { api } = client();
    await expect(api.get("/me", meSchema)).resolves.toEqual({ id: "Bearer cached" });
  });

  it("sends no Authorization header when signed out", async () => {
    server.use(
      http.get(`${BASE}/me`, ({ request }) => HttpResponse.json({ id: String(request.headers.has("Authorization")) })),
    );
    const { api } = client(vi.fn<ApiClientOptions["getToken"]>(async () => null));
    await expect(api.get("/me", meSchema)).resolves.toEqual({ id: "false" });
  });

  it("sends JSON bodies with a content type", async () => {
    server.use(
      http.post(`${BASE}/courses`, async ({ request }) =>
        HttpResponse.json({ id: `${request.headers.get("Content-Type")} ${JSON.stringify(await request.json())}` }),
      ),
    );
    const { api } = client();
    await expect(api.post("/courses", { name: "Bio" }, meSchema)).resolves.toEqual({
      id: 'application/json {"name":"Bio"}',
    });
  });

  it("retries a 401 once with a fresh token", async () => {
    server.use(
      http.get(`${BASE}/me`, ({ request }) =>
        request.headers.get("Authorization") === "Bearer fresh"
          ? HttpResponse.json({ id: "u1" })
          : HttpResponse.json({ detail: "Invalid token" }, { status: 401 }),
      ),
    );
    const { api, getToken, onUnauthorized } = client();
    await expect(api.get("/me", meSchema)).resolves.toEqual({ id: "u1" });
    expect(getToken.mock.calls).toEqual([[false], [true]]);
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("ends the session when a fresh token is rejected too", async () => {
    server.use(http.get(`${BASE}/me`, () => HttpResponse.json({ detail: "Invalid token" }, { status: 401 })));
    const { api, onUnauthorized } = client();
    await expect(api.get("/me")).rejects.toMatchObject({ status: 401, detail: "Invalid token" });
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it("surfaces the API's detail, including validation errors", async () => {
    server.use(
      http.get(`${BASE}/courses/x`, () => HttpResponse.json({ detail: "Course not found" }, { status: 404 })),
      http.post(`${BASE}/courses`, () =>
        HttpResponse.json({ detail: [{ msg: "Field required", loc: ["body", "name"] }] }, { status: 422 }),
      ),
    );
    const { api } = client();
    const notFound = await api.get("/courses/x").catch((error: unknown) => error);
    expect(notFound).toBeInstanceOf(ApiError);
    expect(notFound).toMatchObject({ status: 404, detail: "Course not found", message: "Course not found" });
    await expect(api.post("/courses", {})).rejects.toMatchObject({ status: 422, detail: "Field required" });
  });

  it("falls back to a generic message when the error body isn't JSON", async () => {
    server.use(http.get(`${BASE}/me`, () => new HttpResponse("Bad gateway", { status: 502 })));
    const { api } = client();
    await expect(api.get("/me")).rejects.toMatchObject({ status: 502, detail: "Request failed (502)." });
  });

  it("returns undefined for 204 No Content", async () => {
    server.use(http.delete(`${BASE}/courses/x`, () => new HttpResponse(null, { status: 204 })));
    const { api } = client();
    await expect(api.delete("/courses/x")).resolves.toBeUndefined();
  });

  it("turns a network failure into a readable ApiError", async () => {
    server.use(http.get(`${BASE}/me`, () => HttpResponse.error()));
    const { api } = client();
    await expect(api.get("/me")).rejects.toMatchObject({ status: 0, detail: UNREACHABLE });
  });

  it("rejects a response that doesn't match the schema", async () => {
    server.use(http.get(`${BASE}/me`, () => HttpResponse.json({ userId: "u1" })));
    const { api } = client();
    await expect(api.get("/me", meSchema)).rejects.toBeInstanceOf(z.ZodError);
  });
});
