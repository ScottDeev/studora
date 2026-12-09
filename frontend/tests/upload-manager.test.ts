import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api/http";
import type { StudyDocument } from "@/lib/api/schemas";
import type { UploadOptions } from "@/lib/api/upload";
import { queryKeys } from "@/lib/query/keys";
import { makeStore } from "@/lib/store";
import { createUploadManager, MAX_PARALLEL } from "@/lib/uploads/manager";

import { document } from "./fixtures";
import { testQueryClient } from "./utils";

type Call = { options: UploadOptions; resolve: (doc: StudyDocument) => void; reject: (error: unknown) => void };

function setup() {
  const store = makeStore();
  const queryClient = testQueryClient();
  const calls: Call[] = [];
  const upload = vi.fn(
    (options: UploadOptions) =>
      new Promise<StudyDocument>((resolve, reject) => {
        calls.push({ options, resolve, reject });
        options.signal?.addEventListener("abort", () => reject(new DOMException("cancelled", "AbortError")));
      }),
  );
  let n = 0;
  const manager = createUploadManager({
    dispatch: store.dispatch,
    getState: store.getState,
    queryClient,
    upload,
    newId: () => `u${++n}`,
  });
  const items = () => store.getState().uploads.items;
  return { store, queryClient, manager, calls, upload, items };
}

const pdf = (name: string, size = 1000) => new File([new Uint8Array(size)], name, { type: "application/pdf" });
const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

beforeEach(() => vi.clearAllMocks());

describe("upload manager", () => {
  it("refuses files the API would refuse, before uploading anything", () => {
    const { manager, upload, items } = setup();
    const rejected = manager.add("c1", [new File(["x"], "notes.docx"), pdf("empty.pdf", 0), pdf("ok.pdf")]);
    expect(rejected).toEqual(["notes.docx isn't a PDF. Only PDF files are supported.", "empty.pdf is empty."]);
    expect(items().map((item) => item.fileName)).toEqual(["ok.pdf"]);
    expect(upload).toHaveBeenCalledOnce();
  });

  it(`sends at most ${MAX_PARALLEL} at a time and starts the next when one finishes`, async () => {
    const { manager, calls, items } = setup();
    manager.add(
      "c1",
      ["a", "b", "c", "d", "e"].map((name) => pdf(`${name}.pdf`)),
    );
    expect(calls).toHaveLength(MAX_PARALLEL);
    expect(items().map((item) => item.status)).toEqual(["uploading", "uploading", "uploading", "queued", "queued"]);

    calls[0].resolve(document({ id: "d1", fileName: "a.pdf" }));
    await settle();
    expect(calls).toHaveLength(4);
    expect(items().map((item) => item.fileName)).toEqual(["b.pdf", "c.pdf", "d.pdf", "e.pdf"]);
  });

  it("reports progress in whole percent", () => {
    const { manager, calls, items } = setup();
    manager.add("c1", [pdf("a.pdf")]);
    calls[0].options.onProgress?.(0.426);
    expect(items()[0].progress).toBe(43);
  });

  it("hands an accepted file to the documents list, which then polls it", async () => {
    const { manager, calls, queryClient, items } = setup();
    queryClient.setQueryData(queryKeys.documents.list("c1"), [document({ id: "old" })]);
    manager.add("c1", [pdf("a.pdf")]);
    calls[0].resolve(document({ id: "new", fileName: "a.pdf", processingStatus: "pending" }));
    await settle();
    expect(items()).toEqual([]);
    const list = queryClient.getQueryData<StudyDocument[]>(queryKeys.documents.list("c1"));
    expect(list?.map((item) => item.id)).toEqual(["new", "old"]);
  });

  it("keeps a failed upload with a plain reason, and retries it", async () => {
    const { manager, calls, items } = setup();
    manager.add("c1", [pdf("big.pdf")]);
    calls[0].reject(new ApiError(413, "PDFs can be at most 20 MB"));
    await settle();
    expect(items()[0]).toMatchObject({ status: "failed", error: "PDFs can be at most 20 MB" });

    manager.retry("u1");
    expect(calls).toHaveLength(2);
    expect(calls[1].options.file.name).toBe("big.pdf");
    expect(items()[0].status).toBe("uploading");
  });

  it("cancels an upload in flight without calling it a failure", async () => {
    const { manager, items } = setup();
    manager.add("c1", [pdf("a.pdf")]);
    manager.cancel("u1");
    await settle();
    expect(items()).toEqual([]);
  });

  it("drops everything on sign-out", async () => {
    const { manager, items, calls } = setup();
    manager.add(
      "c1",
      ["a", "b", "c", "d"].map((name) => pdf(`${name}.pdf`)),
    );
    manager.cancelAll();
    await settle();
    expect(items()).toEqual([]);
    expect(calls).toHaveLength(MAX_PARALLEL); // the queued one never started
  });
});
