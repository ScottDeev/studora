import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CreateCourseDialog } from "@/components/courses/create-course-dialog";
import { queryKeys } from "@/lib/query/keys";

import { API, course, renderWithProviders, signedInState, setupMswServer } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const server = setupMswServer();

beforeEach(() => vi.clearAllMocks());

function renderOpen() {
  return renderWithProviders(<CreateCourseDialog />, {
    ...signedInState,
    ui: { sidebarOpen: true, commandOpen: false, createCourseOpen: true, railTab: "chats" },
  });
}

describe("CreateCourseDialog", () => {
  it("needs a title", async () => {
    renderOpen();
    await userEvent.type(screen.getByLabelText("Title"), "   ");
    await userEvent.click(screen.getByRole("button", { name: "Create course" }));
    expect(await screen.findByText("Give the course a title.")).toBeInTheDocument();
  });

  it("creates the course, adds it to the list and opens it", async () => {
    let body: unknown;
    server.use(
      http.post(`${API}/courses`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(course({ id: "c9", title: "Chemistry" }), { status: 201 });
      }),
    );
    const { store, queryClient } = renderOpen();
    queryClient.setQueryData(queryKeys.courses.list(), [course()]);

    await userEvent.type(screen.getByLabelText("Title"), "  Chemistry ");
    await userEvent.type(screen.getByLabelText(/Description/), "Organic");
    await userEvent.click(screen.getByRole("button", { name: "Create course" }));

    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/courses/c9"));
    expect(body).toEqual({ title: "Chemistry", description: "Organic" });
    expect(store.getState().ui.createCourseOpen).toBe(false);
    expect(queryClient.getQueryData(queryKeys.courses.list())).toHaveLength(2);
  });

  it("keeps the dialog open and shows the API's reason on failure", async () => {
    server.use(http.post(`${API}/courses`, () => HttpResponse.json({ detail: "Too many courses" }, { status: 429 })));
    const { store } = renderOpen();
    await userEvent.type(screen.getByLabelText("Title"), "Physics");
    await userEvent.click(screen.getByRole("button", { name: "Create course" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many courses");
    expect(store.getState().ui.createCourseOpen).toBe(true);
    expect(push).not.toHaveBeenCalled();
  });
});
