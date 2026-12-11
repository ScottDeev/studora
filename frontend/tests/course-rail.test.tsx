import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { toast } from "sonner";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CourseRail } from "@/components/courses/course-rail";
import { UploadProvider } from "@/components/documents/upload-provider";

import { conversation, document as studyDocument } from "./fixtures";
import { API, renderWithProviders, setupMswServer } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));
vi.mock("@/lib/api/upload", () => ({ uploadDocument: vi.fn(() => new Promise(() => {})) }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const replace = vi.fn();
let search = new URLSearchParams();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push: vi.fn() }),
  useSearchParams: () => search,
}));

const server = setupMswServer();

const chats = [
  conversation({ id: "old", title: "What is osmosis?", updatedAt: "2026-12-01T10:00:00Z" }),
  conversation({ id: "new", title: "What makes ATP?", updatedAt: "2026-12-08T10:00:00Z" }),
];

beforeEach(() => {
  vi.clearAllMocks();
  search = new URLSearchParams();
  server.use(
    http.get(`${API}/conversations`, () => HttpResponse.json(chats)),
    http.get(`${API}/documents`, () => HttpResponse.json([studyDocument()])),
  );
});

function renderRail() {
  return renderWithProviders(
    <UploadProvider>
      <CourseRail courseId="c1" />
    </UploadProvider>,
  );
}

async function deleteChat(title: string) {
  await userEvent.click(await screen.findByRole("button", { name: `Actions for ${title}` }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "Delete" }));
  await userEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Delete chat" }));
}

describe("CourseRail", () => {
  it("lists the course's chats, most recent first, and marks the open one", async () => {
    search = new URLSearchParams("c=old");
    renderRail();
    const links = within(await screen.findByRole("list", { name: "Chats" })).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      expect.stringContaining("What makes ATP?"),
      expect.stringContaining("What is osmosis?"),
    ]);
    expect(links[0]).toHaveAttribute("href", "/courses/c1?c=new");
    expect(links[1]).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("tab", { name: "Chats 2" })).toHaveAttribute("aria-selected", "true");
  });

  it("says where chats will appear when there are none yet", async () => {
    server.use(http.get(`${API}/conversations`, () => HttpResponse.json([])));
    renderRail();
    expect(await screen.findByText("No chats yet")).toBeInTheDocument();
  });

  it("switches to the course's sources, and remembers the choice for the mobile sheet", async () => {
    const { store } = renderRail();
    await userEvent.click(await screen.findByRole("tab", { name: /Sources/ }));
    expect(await screen.findByRole("list", { name: "Documents" })).toBeInTheDocument();
    expect(store.getState().ui.railTab).toBe("sources");
  });

  it("deletes a chat after confirming, and leaves it if it was open", async () => {
    let deleted = "";
    server.use(
      http.delete(`${API}/conversations/:id`, ({ params }) => {
        deleted = String(params.id);
        return new HttpResponse(null, { status: 204 });
      }),
    );
    search = new URLSearchParams("c=new");
    renderRail();
    await deleteChat("What makes ATP?");

    await waitFor(() => expect(screen.queryByText("What makes ATP?")).not.toBeInTheDocument());
    expect(replace).toHaveBeenCalledWith("/courses/c1");
    await waitFor(() => expect(deleted).toBe("new"));
    expect(toast.success).toHaveBeenCalledWith("Chat deleted");
  });

  it("puts a chat back if the API refuses to delete it", async () => {
    server.use(
      http.delete(`${API}/conversations/old`, async () => {
        await delay(50);
        return HttpResponse.json({ detail: "Conversation not found" }, { status: 404 });
      }),
    );
    renderRail();
    await deleteChat("What is osmosis?");

    await waitFor(() => expect(screen.queryByText("What is osmosis?")).not.toBeInTheDocument());
    expect(await screen.findByText("What is osmosis?")).toBeInTheDocument();
    expect(toast.error).toHaveBeenCalledWith("Couldn't delete the chat", { description: "Conversation not found" });
    expect(replace).not.toHaveBeenCalled(); // it wasn't the open chat
  });
});
