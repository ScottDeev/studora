import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { UNREACHABLE } from "@/lib/api/http";
import { uploadDocument } from "@/lib/api/upload";
import { getIdToken, signOut } from "@/lib/firebase/auth";

import { API } from "./api-client-mock";
import { document } from "./fixtures";
import { setupMswServer } from "./utils";

vi.mock("@/lib/env", () => ({ publicEnv: () => ({ apiUrl: "http://api.test/api/v1" }) }));
vi.mock("@/lib/firebase/auth", () => ({
  getIdToken: vi.fn(async (force: boolean) => (force ? "fresh" : "cached")),
  signOut: vi.fn(),
}));

const server = setupMswServer();

/**
 * jsdom's XHR enforces CORS like a browser: the Authorization header triggers a preflight.
 * Answer it as the backend's CORSMiddleware does (only Authorization and Content-Type allowed),
 * so these tests also prove the upload needs nothing the API doesn't permit.
 */
const CORS = { "Access-Control-Allow-Origin": "*" };

beforeEach(() => {
  vi.clearAllMocks();
  server.use(
    http.options(
      `${API}/documents`,
      () =>
        new HttpResponse(null, {
          status: 200,
          headers: {
            ...CORS,
            "Access-Control-Allow-Methods": "GET, POST, DELETE",
            "Access-Control-Allow-Headers": "Authorization, Content-Type",
          },
        }),
    ),
  );
});

const file = new File([new Uint8Array([0x25, 0x50, 0x44, 0x46])], "cells.pdf", { type: "application/pdf" });

describe("uploadDocument", () => {
  it("sends the course and the file as multipart with the bearer token", async () => {
    let seen: { auth: string | null; courseId: FormDataEntryValue | null; name?: string } | undefined;
    server.use(
      http.post(`${API}/documents`, async ({ request }) => {
        const form = await request.formData();
        const sent = form.get("file");
        seen = {
          auth: request.headers.get("Authorization"),
          courseId: form.get("courseId"),
          // MSW parses with Node's File class, not jsdom's, so check the shape rather than instanceof.
          name: typeof sent === "object" && sent !== null && "name" in sent ? sent.name : undefined,
        };
        return HttpResponse.json(document({ processingStatus: "pending" }), { status: 202, headers: CORS });
      }),
    );
    const result = await uploadDocument({ courseId: "c1", file });
    expect(seen).toEqual({ auth: "Bearer cached", courseId: "c1", name: "cells.pdf" });
    expect(result.processingStatus).toBe("pending");
  });

  it("passes the API's reason through when it refuses the file", async () => {
    server.use(
      http.post(`${API}/documents`, () =>
        HttpResponse.json({ detail: "Only PDF files are supported" }, { status: 415, headers: CORS }),
      ),
    );
    await expect(uploadDocument({ courseId: "c1", file })).rejects.toMatchObject({
      status: 415,
      detail: "Only PDF files are supported",
    });
  });

  it("retries once with a fresh token, then signs out", async () => {
    server.use(
      http.post(`${API}/documents`, () =>
        HttpResponse.json({ detail: "Invalid token" }, { status: 401, headers: CORS }),
      ),
    );
    await expect(uploadDocument({ courseId: "c1", file })).rejects.toMatchObject({ status: 401 });
    expect(vi.mocked(getIdToken).mock.calls).toEqual([[false], [true]]);
    expect(signOut).toHaveBeenCalledOnce();
  });

  it("explains a lost connection", async () => {
    server.use(http.post(`${API}/documents`, () => HttpResponse.error()));
    await expect(uploadDocument({ courseId: "c1", file })).rejects.toMatchObject({ status: 0, detail: UNREACHABLE });
  });

  it("can be cancelled", async () => {
    const controller = new AbortController();
    controller.abort();
    await expect(uploadDocument({ courseId: "c1", file, signal: controller.signal })).rejects.toMatchObject({
      name: "AbortError",
    });
  });
});
