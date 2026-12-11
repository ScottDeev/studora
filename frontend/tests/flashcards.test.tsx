import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { FlashcardsView } from "@/components/flashcards/flashcards-view";
import type { Deck } from "@/lib/api/schemas";
import { makeStore } from "@/lib/store";
import { cardFlipped, cardMarked, deckStarted, reviewStarted, roundResult } from "@/lib/store/flashcards-slice";

import { document as studyDocument } from "./fixtures";
import { API, course, renderWithProviders, setupMswServer } from "./utils";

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

const DECK: Deck = {
  topic: null,
  cards: [
    { front: "Which organelle makes most of a cell's ATP?", back: "Mitochondria.", sources: [SOURCE] },
    { front: "What do ribosomes build?", back: "Proteins.", sources: [SOURCE] },
    { front: "What does the nucleus hold?", back: "DNA.", sources: [SOURCE] },
  ],
};

let requests: unknown[] = [];

beforeEach(() => {
  requests = [];
  server.use(
    http.get(`${API}/documents`, () => HttpResponse.json([studyDocument()])),
    http.post(`${API}/learning-tools/flashcards`, async ({ request }) => {
      requests.push(await request.json());
      return HttpResponse.json(DECK);
    }),
  );
});

function renderCards() {
  return renderWithProviders(<FlashcardsView course={course({ id: "c1", title: "Biology 101" })} />);
}

async function start(topic?: string) {
  if (topic) await userEvent.type(await screen.findByLabelText(/Topic/), topic);
  const button = await screen.findByRole("button", { name: "Make flashcards" });
  await waitFor(() => expect(button).toBeEnabled());
  await userEvent.click(button);
  await screen.findByText("Card 1 of 3");
}

async function flipAndMark(mark: "Knew it" | "Still learning") {
  await userEvent.click(screen.getByRole("button", { name: "Show answer" }));
  await userEvent.click(screen.getByRole("button", { name: mark }));
}

describe("flashcards slice", () => {
  it("marks only after flipping, and reviews just the cards still being learned", () => {
    const store = makeStore();
    const courseId = "c1";
    store.dispatch(deckStarted({ courseId, deck: DECK, settings: { topic: null, count: 3 } }));

    store.dispatch(cardMarked({ courseId, mark: "knew" }));
    expect(store.getState().flashcards.sessions.c1.position).toBe(0); // not flipped yet: nothing happens

    for (const mark of ["knew", "learning", "learning"] as const) {
      store.dispatch(cardFlipped({ courseId }));
      store.dispatch(cardMarked({ courseId, mark }));
    }
    const session = store.getState().flashcards.sessions.c1;
    expect(roundResult(session)).toEqual({ knew: [0], learning: [1, 2] });

    store.dispatch(reviewStarted({ courseId }));
    const review = store.getState().flashcards.sessions.c1;
    expect(review.round).toEqual([1, 2]);
    expect([review.position, review.roundNumber]).toEqual([0, 2]);
  });
});

describe("FlashcardsView", () => {
  it("asks for ten cards from the whole course by default", async () => {
    renderCards();
    await start();
    expect(requests).toEqual([{ courseId: "c1", count: 10 }]);
  });

  it("hides the answer until it's shown, then cites where it came from", async () => {
    const { store } = renderCards();
    await start("cells");
    expect(requests).toEqual([{ courseId: "c1", count: 10, topic: "cells" }]);

    expect(screen.getByText("Which organelle makes most of a cell's ATP?")).toBeVisible();
    // The answer face is rendered for the flip, but hidden from assistive tech and unreachable until shown.
    const answerFace = screen.getByText("Mitochondria.").closest("[aria-hidden]");
    expect(answerFace).toHaveAttribute("aria-hidden", "true");
    expect(answerFace).toHaveAttribute("inert");
    await userEvent.click(screen.getByRole("button", { name: "Show answer" }));

    expect(answerFace).toHaveAttribute("aria-hidden", "false");
    expect(answerFace).not.toHaveAttribute("inert");
    await userEvent.click(screen.getByRole("button", { name: "Open source 1: bio_ch4_cells.pdf, p. 11" }));
    expect(store.getState().chat.focusedSource).toEqual(SOURCE);
  });

  it("goes through a round, then reviews only what's still being learned", async () => {
    renderCards();
    await start();
    await flipAndMark("Knew it");
    await flipAndMark("Still learning");
    await flipAndMark("Still learning");

    expect(await screen.findByRole("heading", { name: "You knew 1 of 3" })).toHaveFocus();
    const stillLearning = screen.getByRole("list");
    expect(within(stillLearning).getByText("What do ribosomes build?")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Review the 2 still learning" }));
    expect(await screen.findByText("Card 1 of 2")).toBeInTheDocument();
    expect(screen.getByText("What do ribosomes build?")).toBeInTheDocument();
    await flipAndMark("Knew it");
    await flipAndMark("Knew it");

    expect(await screen.findByRole("heading", { name: "Review done: you knew 2 of 2" })).toBeInTheDocument();
    expect(screen.getByText("Every card in this round marked as known.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Review the/ })).not.toBeInTheDocument();
  });

  it("works from the keyboard: Space shows the answer, 1 and 2 mark it", async () => {
    renderCards();
    await start();
    await userEvent.keyboard(" ");
    expect(screen.getByText("Mitochondria.")).toBeInTheDocument();
    await userEvent.keyboard("2");
    expect(await screen.findByText("Card 2 of 3")).toBeInTheDocument();
    await userEvent.keyboard(" ");
    await userEvent.keyboard("1");
    expect(await screen.findByText("Card 3 of 3")).toBeInTheDocument();
  });

  it("explains in plain words when the cards couldn't be written", async () => {
    server.use(
      http.post(`${API}/learning-tools/flashcards`, () =>
        HttpResponse.json({ detail: "The model's cards didn't pass the checks. Try again." }, { status: 502 }),
      ),
    );
    renderCards();
    await userEvent.click(await screen.findByRole("button", { name: "Make flashcards" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Couldn't write good enough cards this time. Try again, or pick a topic.",
    );
  });
});
