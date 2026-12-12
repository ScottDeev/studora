import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { OutlineView } from "@/components/outline/outline-view";
import type { Outline } from "@/lib/api/schemas";

import { document as studyDocument } from "./fixtures";
import { API, course, renderWithProviders, setupMswServer, usage } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));

const server = setupMswServer();

const SOURCE = {
  number: 1,
  documentId: "d1",
  documentName: "bio_ch4_cells.pdf",
  pageStart: 11,
  pageEnd: 11,
  text: "Mitochondria are the site of cellular respiration.",
};

function outline(overrides: Partial<Outline> = {}): Outline {
  return {
    id: "o-course",
    topic: null,
    documentIds: ["d1"],
    createdAt: new Date(Date.now() - 2 * 3_600_000).toISOString(),
    topics: [
      {
        title: "Cell energy",
        subtopics: [
          {
            title: "Mitochondria",
            concepts: [{ term: "ATP", meaning: "Produced by mitochondria from glucose." }],
            sources: [SOURCE],
          },
        ],
      },
      {
        title: "Protein synthesis",
        subtopics: [
          {
            title: "Ribosomes",
            concepts: [{ term: "Translation", meaning: "Ribosomes read mRNA to build proteins." }],
            sources: [{ ...SOURCE, number: 2, pageStart: 14, pageEnd: 14 }],
          },
        ],
      },
    ],
    ...overrides,
  };
}

let saved: Outline[] = [];
let made: unknown[] = [];

beforeEach(() => {
  saved = [];
  made = [];
  server.use(
    http.get(`${API}/documents`, () => HttpResponse.json([studyDocument()])),
    http.get(`${API}/learning-tools/outlines`, () => HttpResponse.json(saved)),
    http.post(`${API}/learning-tools/outline`, async ({ request }) => {
      const body = (await request.json()) as { topic?: string };
      made.push(body);
      const topic = body.topic ?? null;
      return HttpResponse.json(
        outline({ id: topic ? `o-${topic}` : "o-course", topic, createdAt: new Date().toISOString() }),
      );
    }),
    http.delete(`${API}/learning-tools/outlines/:id`, () => new HttpResponse(null, { status: 204 })),
  );
});

function renderOutline() {
  return renderWithProviders(<OutlineView course={course({ id: "c1", title: "Biology 101" })} />);
}

async function make(topic?: string) {
  if (topic) await userEvent.type(await screen.findByLabelText(/Topic/), topic);
  const button = await screen.findByRole("button", { name: "Make an outline" });
  await waitFor(() => expect(button).toBeEnabled());
  await userEvent.click(button);
}

describe("OutlineView", () => {
  it("opens the saved course outline straight away, without making one", async () => {
    saved = [outline()];
    renderOutline();
    expect(await screen.findByRole("heading", { name: "Outline of Biology 101", level: 1 })).toBeInTheDocument();
    expect(screen.getByText(/Made 2 hours ago/)).toBeInTheDocument();
    expect(made).toEqual([]);
  });

  it("with nothing saved, makes the whole-course outline on request", async () => {
    renderOutline();
    await screen.findByRole("button", { name: "Make an outline" });
    expect(screen.queryByRole("group", { name: /Number of/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Saved outlines" })).not.toBeInTheDocument();
    await make();

    expect(await screen.findByRole("heading", { name: "Outline of Biology 101", level: 1 })).toHaveFocus();
    expect(made).toEqual([{ courseId: "c1" }]);
  });

  it("shows topics in order, with each subtopic's concepts and sources", async () => {
    saved = [outline()];
    const { store } = renderOutline();
    await screen.findByRole("heading", { name: "Outline of Biology 101" });

    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([
      "01Cell energy",
      "02Protein synthesis",
    ]);
    const energy = screen.getByRole("heading", { name: "Mitochondria", level: 3 }).closest("li")!;
    expect(within(energy).getByRole("term")).toHaveTextContent("ATP");
    expect(within(energy).getByRole("definition")).toHaveTextContent("Produced by mitochondria from glucose.");

    await userEvent.click(within(energy).getByRole("button", { name: "Open source 1: bio_ch4_cells.pdf, p. 11" }));
    expect(store.getState().chat.focusedSource).toEqual(SOURCE);
  });

  it("lists saved outlines, opens one, and goes back to the list", async () => {
    saved = [outline({ id: "o-cells", topic: "cells" }), outline()];
    renderOutline();
    await userEvent.click(await screen.findByRole("button", { name: "All outlines" }));

    const list = within(screen.getByRole("region", { name: "Saved outlines" }));
    expect(list.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      expect.stringContaining("cells"),
      expect.stringContaining("Whole course"),
    ]);
    await userEvent.click(list.getByRole("button", { name: /^cells/ }));
    expect(await screen.findByRole("heading", { name: "Outline: cells" })).toHaveFocus();
  });

  it("makes a topic outline, which joins the saved list", async () => {
    saved = [outline()];
    renderOutline();
    await userEvent.click(await screen.findByRole("button", { name: "All outlines" }));
    await make("cells");

    expect(await screen.findByRole("heading", { name: "Outline: cells" })).toBeInTheDocument();
    expect(made).toEqual([{ courseId: "c1", topic: "cells" }]);
    await userEvent.click(screen.getByRole("button", { name: "All outlines" }));
    expect(screen.getAllByRole("button", { name: /^(cells|Whole course)/ })).toHaveLength(2);
  });

  it("flags an outline the course has changed since, and updates it in place", async () => {
    saved = [outline({ documentIds: ["d1"] })];
    server.use(
      http.get(`${API}/documents`, () =>
        HttpResponse.json([studyDocument(), studyDocument({ id: "d2", fileName: "genes.pdf" })]),
      ),
    );
    renderOutline();
    expect(
      await screen.findByText("Your course has changed since this outline was made: 1 document added."),
    ).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Update outline" }));
    expect(await screen.findByText(/Made just now/)).toBeInTheDocument();
    expect(made).toEqual([{ courseId: "c1" }]);
  });

  it("deletes a saved outline after asking", async () => {
    saved = [outline({ id: "o-cells", topic: "cells" })];
    renderOutline();
    await userEvent.click(await screen.findByRole("button", { name: "Delete outline: cells" }));
    saved = [];
    await userEvent.click(await screen.findByRole("button", { name: "Delete outline" }));

    await waitFor(() => expect(screen.queryByRole("button", { name: /^cells/ })).not.toBeInTheDocument());
    expect(screen.queryByRole("heading", { name: "Saved outlines" })).not.toBeInTheDocument();
  });

  it("shows how many study sets are left today", async () => {
    renderOutline();
    expect(await screen.findByText("10 of 10 study sets left today.")).toBeInTheDocument();
  });

  it("can't make one once today's study sets are used up", async () => {
    server.use(http.get(`${API}/me/usage`, () => HttpResponse.json(usage({ study: 10 }))));
    renderOutline();
    expect(await screen.findByText(/You've used today's 10 study sets\. More at/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Make an outline" })).toBeDisabled();
  });

  it("says what's happening while it's written, and can be cancelled", async () => {
    server.use(http.post(`${API}/learning-tools/outline`, () => new Promise(() => {})));
    renderOutline();
    await make();
    expect(await screen.findByText("Writing an outline from across your course…")).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(await screen.findByRole("button", { name: "Make an outline" })).toBeInTheDocument();
  });

  it("explains in plain words when the outline couldn't be written", async () => {
    server.use(
      http.post(`${API}/learning-tools/outline`, () =>
        HttpResponse.json({ detail: "The model's outline didn't pass the checks. Try again." }, { status: 502 }),
      ),
    );
    renderOutline();
    await make();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Couldn't write a good enough outline this time. Try again, or pick a topic.",
    );
  });
});
