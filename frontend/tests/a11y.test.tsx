import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CourseDashboard } from "@/components/courses/course-dashboard";
import { CourseWorkspace } from "@/components/courses/course-workspace";
import { UploadProvider } from "@/components/documents/upload-provider";

import { conversation, document as studyDocument } from "./fixtures";
import { API, course, renderWithProviders, setupMswServer, signedInState } from "./utils";

vi.mock("@/lib/api/client", () => import("./api-client-mock"));
vi.mock("@/lib/api/upload", () => ({ uploadDocument: vi.fn() }));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

let search = new URLSearchParams();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  useParams: () => ({ courseId: "c1" }),
  useSearchParams: () => search,
}));

const server = setupMswServer();

/**
 * axe's automated WCAG checks. Two rules are left to the browser (Lighthouse, or axe in DevTools):
 * colour contrast, because jsdom doesn't compute styles, and "region", because these render one
 * component, not a whole page with its header and landmarks.
 */
async function violations(container: HTMLElement) {
  const results = await axe.run(container, {
    rules: { "color-contrast": { enabled: false }, region: { enabled: false } },
  });
  return results.violations.map((violation) => ({
    rule: violation.id,
    help: violation.help,
    nodes: violation.nodes.map((node) => node.html),
  }));
}

const SOURCE = {
  number: 1,
  documentId: "d1",
  documentName: "bio_ch4_cells.pdf",
  pageStart: 11,
  pageEnd: 11,
  text: "Mitochondria are the site of cellular respiration.",
};

beforeEach(() => {
  search = new URLSearchParams();
  server.use(
    http.get(`${API}/courses`, () => HttpResponse.json([course({ id: "c1" }), course({ id: "c2", title: "Algebra" })])),
    http.get(`${API}/courses/c1`, () => HttpResponse.json(course({ id: "c1" }))),
    http.get(`${API}/documents`, () => HttpResponse.json([studyDocument()])),
    http.get(`${API}/conversations`, () => HttpResponse.json([conversation()])),
    http.get(`${API}/conversations/conv1`, () =>
      HttpResponse.json({
        ...conversation(),
        messages: [
          {
            id: "m1",
            role: "user",
            content: "What makes ATP?",
            createdAt: "2026-12-08T10:00:00Z",
            sources: [],
            abstained: false,
            generalKnowledge: false,
            invalidCitations: [],
          },
          {
            id: "m2",
            role: "assistant",
            content: "Mitochondria make ATP [1][4].\n\nFrom general knowledge: bacteria do too.",
            createdAt: "2026-12-08T10:00:01Z",
            sources: [SOURCE],
            abstained: false,
            generalKnowledge: true,
            invalidCitations: [4],
          },
        ],
      }),
    ),
  );
});

describe("accessibility (axe)", () => {
  it("the dashboard", async () => {
    const { container } = renderWithProviders(<CourseDashboard />);
    await screen.findByText("Algebra");
    expect(await violations(container)).toEqual([]);
  });

  it("the edit course dialog", async () => {
    renderWithProviders(<CourseDashboard />);
    await userEvent.click(await screen.findByRole("button", { name: "Actions for Algebra" }));
    await userEvent.click(await screen.findByRole("menuitem", { name: "Edit course" }));
    expect(await violations(await screen.findByRole("dialog", { name: "Edit course" }))).toEqual([]);
  });

  it("the course workspace with a cited answer, general knowledge and a bad citation", async () => {
    search = new URLSearchParams("c=conv1");
    const { container } = renderWithProviders(
      <UploadProvider>
        <CourseWorkspace />
      </UploadProvider>,
    );
    await screen.findByRole("button", { name: "Source 1: bio_ch4_cells.pdf, p. 11" });
    await screen.findByRole("list", { name: "Chats" });
    expect(await violations(container)).toEqual([]);
  });

  it("a new chat's welcome screen", async () => {
    const { container } = renderWithProviders(
      <UploadProvider>
        <CourseWorkspace />
      </UploadProvider>,
    );
    await screen.findByText(/Ask anything about your 1 ready document/);
    expect(await violations(container)).toEqual([]);
  });

  it("the quiz setup, reached through the workspace's tool switch", async () => {
    search = new URLSearchParams("tool=quiz");
    const { container } = renderWithProviders(
      <UploadProvider>
        <CourseWorkspace />
      </UploadProvider>,
    );
    await screen.findByRole("heading", { name: "Quiz yourself" });
    expect(screen.getByRole("link", { name: "Quiz" })).toHaveAttribute("aria-current", "page");
    expect(await violations(container)).toEqual([]);
  });

  it("a quiz question after a wrong answer", async () => {
    search = new URLSearchParams("tool=quiz");
    const { container } = renderWithProviders(
      <UploadProvider>
        <CourseWorkspace />
      </UploadProvider>,
      {
        ...signedInState,
        quiz: {
          settings: {},
          attempts: {
            c1: {
              topic: "cells",
              current: 0,
              answers: [2],
              questions: [
                {
                  question: "Which organelle makes most of a cell's ATP?",
                  options: ["Ribosome", "Mitochondrion", "Nucleus", "Golgi body"],
                  correctOption: 1,
                  explanation: "Cellular respiration happens in the mitochondria.",
                  sources: [SOURCE],
                },
              ],
            },
          },
        },
      },
    );
    await screen.findByRole("button", { name: "See results" });
    expect(await violations(container)).toEqual([]);
  });

  it("the flashcards setup, reached through the workspace's tool switch", async () => {
    search = new URLSearchParams("tool=flashcards");
    const { container } = renderWithProviders(
      <UploadProvider>
        <CourseWorkspace />
      </UploadProvider>,
    );
    await screen.findByRole("heading", { name: "Flashcards" });
    expect(screen.getByRole("link", { name: "Cards" })).toHaveAttribute("aria-current", "page");
    expect(await violations(container)).toEqual([]);
  });

  it("a flashcard with its answer shown", async () => {
    search = new URLSearchParams("tool=flashcards");
    const { container } = renderWithProviders(
      <UploadProvider>
        <CourseWorkspace />
      </UploadProvider>,
      {
        ...signedInState,
        flashcards: {
          settings: {},
          sessions: {
            c1: {
              topic: "cells",
              cards: [
                { front: "Which organelle makes most of a cell's ATP?", back: "Mitochondria.", sources: [SOURCE] },
              ],
              marks: [null],
              round: [0],
              position: 0,
              flipped: true,
              roundNumber: 1,
            },
          },
        },
      },
    );
    await screen.findByRole("button", { name: "Knew it" });
    expect(await violations(container)).toEqual([]);
  });

  it("an outline with cited subtopics", async () => {
    search = new URLSearchParams("tool=outline");
    server.use(
      http.get(`${API}/learning-tools/outlines`, () =>
        HttpResponse.json([
          {
            id: "o1",
            topic: null,
            documentIds: ["d1"],
            createdAt: "2026-12-12T10:00:00Z",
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
            ],
          },
        ]),
      ),
    );
    const { container } = renderWithProviders(
      <UploadProvider>
        <CourseWorkspace />
      </UploadProvider>,
    );
    await screen.findByRole("heading", { name: /Outline of/ });
    expect(screen.getByRole("link", { name: "Outline" })).toHaveAttribute("aria-current", "page");
    expect(await violations(container)).toEqual([]);
  });

  it("the outline list, with a saved topic outline", async () => {
    search = new URLSearchParams("tool=outline");
    server.use(
      http.get(`${API}/learning-tools/outlines`, () =>
        HttpResponse.json([
          {
            id: "o1",
            topic: "cells",
            documentIds: ["d1"],
            createdAt: "2026-12-12T10:00:00Z",
            topics: [
              {
                title: "Cell energy",
                subtopics: [
                  { title: "Mitochondria", concepts: [{ term: "ATP", meaning: "Energy." }], sources: [SOURCE] },
                ],
              },
            ],
          },
        ]),
      ),
    );
    const { container } = renderWithProviders(
      <UploadProvider>
        <CourseWorkspace />
      </UploadProvider>,
    );
    await screen.findByRole("button", { name: "Delete outline: cells" });
    expect(await violations(container)).toEqual([]);
  });
});
