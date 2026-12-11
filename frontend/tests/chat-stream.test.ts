import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { StreamCutOffError, StreamFailedError, streamChat } from "@/lib/api/chat-stream";
import { getIdToken, signOut } from "@/lib/firebase/auth";

import { API } from "./api-client-mock";
import { setupMswServer } from "./utils";

vi.mock("@/lib/env", () => ({ publicEnv: () => ({ apiUrl: "http://api.test/api/v1" }) }));
vi.mock("@/lib/firebase/auth", () => ({
  getIdToken: vi.fn(async (force: boolean) => (force ? "fresh" : "cached")),
  signOut: vi.fn(),
}));

const server = setupMswServer();

beforeEach(() => vi.clearAllMocks());

const SOURCE = { number: 1, documentId: "bio", documentName: "bio.pdf", pageStart: 11, pageEnd: 11, text: "ATP." };
const DONE = {
  conversationId: "conv1",
  abstained: false,
  abstainReason: null,
  generalKnowledge: false,
  invalidCitations: [7],
};

const event = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;

/** An SSE body sent in the given chunks, the way a network delivers it: boundaries anywhere. */
function sse(chunks: string[]) {
  const encoder = new TextEncoder();
  const body = new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
  return new HttpResponse(body, { headers: { "Content-Type": "text/event-stream" } });
}

function handlers() {
  return { onToken: vi.fn(), onSources: vi.fn(), onDone: vi.fn() };
}

describe("streamChat", () => {
  it("reads tokens, then sources, then done, whatever the chunk boundaries", async () => {
    let body: unknown;
    let auth: string | null = null;
    const full =
      event("token", { content: "Mitochondria " }) + ": ping\n\n" + event("token", { content: "make ATP [1]." });
    server.use(
      http.post(`${API}/chat/stream`, async ({ request }) => {
        body = await request.json();
        auth = request.headers.get("Authorization");
        // Split mid-event and mid-JSON on purpose.
        return sse([
          full.slice(0, 17),
          full.slice(17, 60),
          full.slice(60),
          event("sources", { sources: [SOURCE] }),
          event("done", DONE),
        ]);
      }),
    );
    const on = handlers();
    await streamChat({ message: "What makes ATP?", courseId: "c1" }, on);

    expect(body).toEqual({ message: "What makes ATP?", courseId: "c1" });
    expect(auth).toBe("Bearer cached");
    expect(on.onToken.mock.calls.map(([text]) => text).join("")).toBe("Mitochondria make ATP [1].");
    expect(on.onSources).toHaveBeenCalledWith([SOURCE]);
    expect(on.onDone).toHaveBeenCalledWith(DONE);
  });

  it("accepts sources without passage text (answers saved before passages were kept)", async () => {
    const old = { number: 1, documentId: "bio", documentName: "bio.pdf", pageStart: 11, pageEnd: 11 };
    server.use(http.post(`${API}/chat/stream`, () => sse([event("sources", { sources: [old] }), event("done", DONE)])));
    const on = handlers();
    await streamChat({ message: "q", courseId: "c1" }, on);
    expect(on.onSources).toHaveBeenCalledWith([{ ...old, text: "" }]);
  });

  it("reports a failure mid-answer with its own message, not the API's", async () => {
    server.use(
      http.post(`${API}/chat/stream`, () =>
        sse([event("token", { content: "Partly" }), event("error", { message: "Generation failed" })]),
      ),
    );
    await expect(streamChat({ message: "q", courseId: "c1" }, handlers())).rejects.toBeInstanceOf(StreamFailedError);
  });

  it("notices a stream that ends without done", async () => {
    server.use(http.post(`${API}/chat/stream`, () => sse([event("token", { content: "Cut" })])));
    await expect(streamChat({ message: "q", courseId: "c1" }, handlers())).rejects.toBeInstanceOf(StreamCutOffError);
  });

  it("passes refusals before streaming through as API errors", async () => {
    server.use(
      http.post(`${API}/chat/stream`, () =>
        HttpResponse.json({ detail: "This conversation belongs to a different course" }, { status: 400 }),
      ),
    );
    await expect(streamChat({ message: "q", courseId: "c1", conversationId: "x" }, handlers())).rejects.toMatchObject({
      status: 400,
      detail: "This conversation belongs to a different course",
    });
  });

  it("retries once with a fresh token, then signs out", async () => {
    server.use(http.post(`${API}/chat/stream`, () => HttpResponse.json({ detail: "Invalid token" }, { status: 401 })));
    await expect(streamChat({ message: "q", courseId: "c1" }, handlers())).rejects.toMatchObject({ status: 401 });
    expect(vi.mocked(getIdToken).mock.calls).toEqual([[false], [true]]);
    expect(signOut).toHaveBeenCalledOnce();
  });
});
