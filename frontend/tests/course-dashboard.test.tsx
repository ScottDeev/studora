import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { toast } from "sonner";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CourseDashboard } from "@/components/courses/course-dashboard";

import { API, course, renderWithProviders, setupMswServer } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const server = setupMswServer();

const older = course({ id: "old", title: "Algebra", updatedAt: "2026-11-01T10:00:00Z" });
const newer = course({ id: "new", title: "Biology", updatedAt: "2026-12-08T10:00:00Z" });

function serve(courses = [older, newer]) {
  server.use(
    http.get(`${API}/courses`, () => HttpResponse.json(courses)),
    http.get(`${API}/documents`, () =>
      HttpResponse.json([
        {
          id: "d1",
          courseId: "new",
          fileName: "cells.pdf",
          fileSize: 1,
          processingStatus: "completed",
          pageCount: 3,
          chunkCount: 9,
          error: null,
          createdAt: "2026-12-08T10:00:00Z",
          updatedAt: "2026-12-08T10:00:00Z",
        },
      ]),
    ),
    http.get(`${API}/conversations`, () => HttpResponse.json([])),
  );
}

beforeEach(() => vi.clearAllMocks());

describe("CourseDashboard", () => {
  it("lists courses newest first with their counts", async () => {
    serve();
    renderWithProviders(<CourseDashboard />);
    const titles = await screen.findAllByRole("heading", { level: 2 });
    expect(titles.map((title) => title.textContent)).toEqual(["Biology", "Algebra"]);
    const biology = screen.getByRole("link", { name: /Biology/ });
    expect(biology).toHaveAttribute("href", "/courses/new");
    expect(await within(biology).findByText("1 document")).toBeInTheDocument();
    expect(within(biology).getByText("0 chats")).toBeInTheDocument();
  });

  it("invites the first course when there are none", async () => {
    serve([]);
    const { store } = renderWithProviders(<CourseDashboard />);
    await userEvent.click(await screen.findByRole("button", { name: "New course" }));
    expect(store.getState().ui.createCourseOpen).toBe(true);
  });

  it("removes a course at once and puts it back if the API refuses", async () => {
    serve();
    server.use(
      http.delete(`${API}/courses/old`, async () => {
        await delay(50);
        return HttpResponse.json({ detail: "Storage unavailable" }, { status: 503 });
      }),
    );
    renderWithProviders(<CourseDashboard />);

    await userEvent.click(await screen.findByRole("button", { name: "Actions for Algebra" }));
    await userEvent.click(await screen.findByRole("menuitem", { name: "Delete course" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("This deletes the course, its 0 documents and 0 conversations.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Delete course" }));

    await waitFor(() => expect(screen.queryByRole("heading", { name: "Algebra" })).not.toBeInTheDocument());
    expect(await screen.findByRole("heading", { name: "Algebra" })).toBeInTheDocument();
    expect(toast.error).toHaveBeenCalledWith('Couldn\'t delete "Algebra"', {
      description: "Something went wrong on our side. Try again in a moment.",
    });
  });

  it("explains a lost connection and recovers on retry", async () => {
    server.use(
      http.get(`${API}/courses`, () => HttpResponse.error()),
      http.get(`${API}/documents`, () => HttpResponse.json([])),
      http.get(`${API}/conversations`, () => HttpResponse.json([])),
    );
    renderWithProviders(<CourseDashboard />);
    expect(await screen.findByText("Can't connect to Studora")).toBeInTheDocument();
    expect(screen.getByText("Check your internet connection and try again.")).toBeInTheDocument();
    serve();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "Biology" })).toBeInTheDocument();
  });

  it("offers a retry when the list fails", async () => {
    server.use(
      http.get(`${API}/courses`, () => HttpResponse.json({ detail: "Database unavailable" }, { status: 503 })),
      http.get(`${API}/documents`, () => HttpResponse.json([])),
      http.get(`${API}/conversations`, () => HttpResponse.json([])),
    );
    renderWithProviders(<CourseDashboard />);
    // A server failure is explained in plain words; the API's internal detail stays hidden.
    expect(await screen.findByText("Studora is having trouble")).toBeInTheDocument();
    expect(screen.queryByText("Database unavailable")).not.toBeInTheDocument();
    serve();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "Biology" })).toBeInTheDocument();
  });
});
