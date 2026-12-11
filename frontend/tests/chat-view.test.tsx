import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChatView } from "@/components/chat/chat-view";
import { SourceViewer } from "@/components/chat/source-viewer";
import { UploadProvider } from "@/components/documents/upload-provider";
import { streamChat, type StreamHandlers } from "@/lib/api/chat-stream";
import type { DoneEvent, Source } from "@/lib/api/schemas";

import { document as studyDocument } from "./fixtures";
import { API, course, renderWithProviders, setupMswServer, signedInState } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));
vi.mock("@/lib/api/upload", () => ({ uploadDocument: vi.fn() }));
vi.mock("@/lib/api/chat-stream", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/chat-stream")>()),
  streamChat: vi.fn(),
}));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const replace = vi.fn();
const push = vi.fn();
let search = new URLSearchParams();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push }),
  useSearchParams: () => search,
}));

const server = setupMswServer();

const SOURCE: Source = {
  number: 1,
  documentId: "d1",
  documentName: "bio_ch4_cells.pdf",
  pageStart: 11,
  pageEnd: 11,
  text: "Mitochondria are the site of cellular respiration.",
};
const done = (overrides: Partial<DoneEvent> = {}): DoneEvent => ({
  conversationId: "conv1",
  abstained: false,
  abstainReason: null,
  generalKnowledge: false,
  invalidCitations: [],
  ...overrides,
});

/** Make the next answer stream these tokens, then sources and done. */
function answerWith(tokens: string[], sources: Source[], end: DoneEvent) {
  vi.mocked(streamChat).mockImplementationOnce(async (_request, on: StreamHandlers) => {
    for (const token of tokens) on.onToken(token);
    on.onSources(sources);
    on.onDone(end);
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  search = new URLSearchParams();
  server.use(http.get(`${API}/documents`, () => HttpResponse.json([studyDocument()])));
});

function renderChat() {
  return renderWithProviders(
    <UploadProvider>
      <ChatView course={course({ id: "c1", title: "Biology 101" })} />
    </UploadProvider>,
  );
}

async function ask(question: string) {
  const input = await screen.findByLabelText("Your question");
  await waitFor(() => expect(input).toBeEnabled()); // enabled once a ready document has loaded
  await userEvent.type(input, question);
  await userEvent.keyboard("{Enter}");
}

describe("ChatView", () => {
  it("suggests questions about a ready document", async () => {
    renderChat();
    expect(
      await screen.findByRole("button", { name: "Summarise the main ideas in bio_ch4_cells" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Ask anything about your 1 ready document/)).toBeInTheDocument();
    // Testing yourself is the quiz's job, not chat's.
    expect(screen.getByRole("link", { name: "Test yourself with a quiz on this course" })).toHaveAttribute(
      "href",
      "/courses/c1?tool=quiz",
    );
  });

  it("streams a cited answer, opens the passage, and moves to the new conversation's URL", async () => {
    answerWith(["Mitochondria make ", "ATP [1]."], [SOURCE], done());
    const { store } = renderChat();
    await ask("What makes ATP?");

    expect(streamChat).toHaveBeenCalledWith(
      { message: "What makes ATP?", courseId: "c1" },
      expect.anything(),
      expect.any(AbortSignal),
    );
    expect(await screen.findByText("What makes ATP?")).toBeInTheDocument();
    const chip = await screen.findByRole("button", { name: "Source 1: bio_ch4_cells.pdf, p. 11" });
    await userEvent.click(chip);
    expect(store.getState().chat.focusedSource).toEqual(SOURCE);
    expect(replace).toHaveBeenCalledWith("/courses/c1?c=conv1");
    expect(screen.getByText("Answer ready.")).toBeInTheDocument();
  });

  it("keeps the finished answer on screen while the new conversation's saved copy loads", async () => {
    // The moment after the first answer: the URL has just gained ?c=conv1, and its fetch hasn't landed.
    search = new URLSearchParams("c=conv1");
    server.use(http.get(`${API}/conversations/conv1`, () => new Promise<never>(() => {})));
    renderWithProviders(
      <UploadProvider>
        <ChatView course={course({ id: "c1", title: "Biology 101" })} />
      </UploadProvider>,
      {
        ...signedInState,
        chat: {
          focusedSource: null,
          stream: {
            status: "done",
            courseId: "c1",
            conversationId: null,
            baseCount: 0,
            question: "What makes ATP?",
            answer: "Mitochondria make ATP [1].",
            sources: [SOURCE],
            done: done(),
            error: null,
          },
        },
      },
    );
    expect(await screen.findByText("What makes ATP?")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Source 1: bio_ch4_cells.pdf, p. 11" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Loading conversation")).not.toBeInTheDocument();
  });

  it("shows an answer not found in the materials as a notice with a hint, not an error", async () => {
    answerWith(
      ["I couldn't find this in your course materials."],
      [],
      done({ abstained: true, abstainReason: "low_relevance" }),
    );
    renderChat();
    await ask("Who won the 1998 World Cup?");
    expect(await screen.findByText("I couldn't find this in your course materials.")).toBeInTheDocument();
    expect(screen.getByText(/Nothing in this course's PDFs matched closely/)).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("sets general knowledge apart and strikes citations that match no source", async () => {
    answerWith(
      ["ATP [1][7].\n\nFrom general knowledge: bacteria make ATP too."],
      [SOURCE],
      done({ generalKnowledge: true, invalidCitations: [7] }),
    );
    renderChat();
    await ask("What makes ATP?");
    expect(await screen.findByText("Not from your materials")).toBeInTheDocument();
    expect(screen.getByText(/bacteria make ATP too/)).toBeInTheDocument();
    expect(screen.getByLabelText("Citation 7 doesn't match a source")).toBeInTheDocument();
  });

  it("stops on request and says the answer wasn't saved", async () => {
    vi.mocked(streamChat).mockImplementationOnce(
      (_request, on, signal) =>
        new Promise((_resolve, reject) => {
          on.onToken("Mitochondria are");
          signal?.addEventListener("abort", () => reject(new DOMException("stopped", "AbortError")));
        }),
    );
    renderChat();
    await ask("What makes ATP?");
    await userEvent.click(await screen.findByRole("button", { name: "Stop answering" }));
    expect(await screen.findByText("Stopped. This answer wasn't saved.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send question" })).toBeInTheDocument();
  });

  it("continues a saved conversation, sending its id", async () => {
    search = new URLSearchParams("c=conv1");
    server.use(
      http.get(`${API}/conversations/conv1`, () =>
        HttpResponse.json({
          id: "conv1",
          courseId: "c1",
          title: "What makes ATP?",
          createdAt: "2026-12-09T10:00:00Z",
          updatedAt: "2026-12-09T10:00:00Z",
          messages: [
            {
              id: "m1",
              role: "user",
              content: "What makes ATP?",
              createdAt: "2026-12-09T10:00:00Z",
              sources: [],
              abstained: false,
              generalKnowledge: false,
              invalidCitations: [],
            },
            {
              id: "m2",
              role: "assistant",
              content: "Mitochondria [1].",
              createdAt: "2026-12-09T10:00:01Z",
              sources: [SOURCE],
              abstained: false,
              generalKnowledge: false,
              invalidCitations: [],
            },
          ],
        }),
      ),
    );
    answerWith(["Through respiration [1]."], [SOURCE], done());
    renderChat();
    expect(await screen.findByText("What makes ATP?")).toBeInTheDocument();
    const sourceList = screen.getByRole("button", { name: "Open source 1: bio_ch4_cells.pdf, p. 11" });
    expect(sourceList).toBeInTheDocument();

    await ask("How?");
    expect(streamChat).toHaveBeenCalledWith(
      { message: "How?", courseId: "c1", conversationId: "conv1" },
      expect.anything(),
      expect.any(AbortSignal),
    );
  });

  it("explains a failed answer in plain words", async () => {
    vi.mocked(streamChat).mockRejectedValueOnce(new (await import("@/lib/api/chat-stream")).StreamFailedError());
    renderChat();
    await ask("What makes ATP?");
    expect(await screen.findByRole("alert")).toHaveTextContent("Studora couldn't finish this answer. Try again.");
  });
});

describe("SourceViewer", () => {
  it("shows the passage, or says why it can't for older answers", () => {
    const { rerender } = renderWithProviders(<SourceViewer source={SOURCE} onClose={() => {}} />);
    expect(screen.getByText(SOURCE.text)).toBeInTheDocument();
    rerender(<SourceViewer source={{ ...SOURCE, text: "" }} onClose={() => {}} />);
    expect(screen.getByText(/saved before Studora kept the passage text/)).toBeInTheDocument();
    expect(screen.getByText("p. 11")).toBeInTheDocument();
  });
});
