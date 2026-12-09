import { renderHook, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { toast } from "sonner";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SourcesPanel } from "@/components/documents/sources-panel";
import { UploadProvider } from "@/components/documents/upload-provider";
import { useProcessingToasts } from "@/hooks/use-documents";
import { uploadDocument } from "@/lib/api/upload";

import { document } from "./fixtures";
import { API, renderWithProviders, setupMswServer } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));
vi.mock("@/lib/api/upload", () => ({ uploadDocument: vi.fn(() => new Promise(() => {})) }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const server = setupMswServer();

beforeEach(() => vi.clearAllMocks());

const docs = [
  document({ id: "ok", fileName: "bio_ch4_cells.pdf" }),
  document({ id: "busy", fileName: "lecture2.pdf", processingStatus: "processing", pageCount: null }),
  document({ id: "bad", fileName: "scan.pdf", processingStatus: "failed", error: "scan.pdf has no extractable text" }),
];

function renderPanel() {
  server.use(http.get(`${API}/documents`, () => HttpResponse.json(docs)));
  return renderWithProviders(
    <UploadProvider>
      <SourcesPanel courseId="c1" />
    </UploadProvider>,
  );
}

describe("SourcesPanel", () => {
  it("shows each document's live status in words, not only colour", async () => {
    renderPanel();
    const list = await screen.findByRole("list", { name: "Documents" });
    expect(within(list).getByText("32 pages · 2.3 MB")).toBeInTheDocument();
    expect(within(list).getByText("Reading and indexing…")).toBeInTheDocument();
    expect(within(list).getByText("scan.pdf has no extractable text")).toBeInTheDocument();
    expect(within(list).getByLabelText("Failed")).toBeInTheDocument();
  });

  it("queues chosen PDFs and explains refused files", async () => {
    const user = userEvent.setup({ applyAccept: false });
    const { store, container } = renderPanel();
    await screen.findByRole("list", { name: "Documents" });
    const input = container.querySelector<HTMLInputElement>('input[type="file"]')!;
    await user.upload(input, [
      new File(["%PDF"], "chapter5.pdf", { type: "application/pdf" }),
      new File(["x"], "notes.docx"),
    ]);
    expect(uploadDocument).toHaveBeenCalledOnce();
    expect(store.getState().uploads.items).toMatchObject([{ fileName: "chapter5.pdf", status: "uploading" }]);
    expect(await screen.findByText("Uploading… 0%")).toBeInTheDocument();
    expect(toast.error).toHaveBeenCalledWith("Can't upload that file", {
      description: "notes.docx isn't a PDF. Only PDF files are supported.",
    });
  });

  it("deletes a document after confirming, and restores it if the API refuses", async () => {
    server.use(
      http.delete(`${API}/documents/ok`, async () => {
        await delay(50);
        return HttpResponse.json({ detail: "Document not found" }, { status: 404 });
      }),
    );
    renderPanel();
    await userEvent.click(await screen.findByRole("button", { name: "Actions for bio_ch4_cells.pdf" }));
    await userEvent.click(await screen.findByRole("menuitem", { name: "Delete" }));
    await userEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(screen.queryByText("bio_ch4_cells.pdf")).not.toBeInTheDocument());
    expect(await screen.findByText("bio_ch4_cells.pdf")).toBeInTheDocument();
    expect(toast.error).toHaveBeenCalledWith("Couldn't delete bio_ch4_cells.pdf", {
      description: "Document not found",
    });
  });
});

describe("useProcessingToasts", () => {
  it("announces documents that finish while you watch, but not on first load", () => {
    const { rerender } = renderHook(({ list }) => useProcessingToasts(list), {
      initialProps: { list: [document({ id: "a" }), document({ id: "b", processingStatus: "processing" })] },
    });
    expect(toast.success).not.toHaveBeenCalled();

    rerender({
      list: [
        document({ id: "a" }),
        document({ id: "b", fileName: "lecture2.pdf" }),
        document({ id: "c", fileName: "scan.pdf", processingStatus: "failed", error: "No text layer" }),
      ],
    });
    expect(toast.success).toHaveBeenCalledExactlyOnceWith("lecture2.pdf is ready", expect.anything());
    expect(toast.error).toHaveBeenCalledWith("Couldn't process scan.pdf", { description: "No text layer" });
  });
});
