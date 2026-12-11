import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { QuizView } from "@/components/quiz/quiz-view";
import type { Quiz } from "@/lib/api/schemas";
import { makeStore } from "@/lib/store";
import { optionChosen, questionAdvanced, quizStarted, score } from "@/lib/store/quiz-slice";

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

const QUIZ: Quiz = {
  topic: null,
  questions: [
    {
      question: "Which organelle makes most of a cell's ATP?",
      options: ["Ribosome", "Mitochondrion", "Nucleus", "Golgi body"],
      correctOption: 1,
      explanation: "Cellular respiration happens in the mitochondria.",
      sources: [SOURCE],
    },
    {
      question: "What do ribosomes build?",
      options: ["Proteins", "Lipids", "Glucose", "DNA"],
      correctOption: 0,
      explanation: "Ribosomes join amino acids into proteins.",
      sources: [SOURCE],
    },
  ],
};

let requests: unknown[] = [];

beforeEach(() => {
  requests = [];
  server.use(
    http.get(`${API}/documents`, () => HttpResponse.json([studyDocument()])),
    http.post(`${API}/learning-tools/quiz`, async ({ request }) => {
      requests.push(await request.json());
      return HttpResponse.json(QUIZ);
    }),
  );
});

function renderQuiz() {
  return renderWithProviders(<QuizView course={course({ id: "c1", title: "Biology 101" })} />);
}

async function start(topic?: string, count?: string) {
  if (topic) await userEvent.type(await screen.findByLabelText(/Topic/), topic);
  if (count) await userEvent.click(screen.getByRole("radio", { name: count }));
  const button = await screen.findByRole("button", { name: "Start quiz" });
  await waitFor(() => expect(button).toBeEnabled()); // once a ready document has loaded
  await userEvent.click(button);
}

describe("quiz slice", () => {
  it("keeps the first answer, advances only once answered, and scores", () => {
    const store = makeStore();
    const courseId = "c1";
    store.dispatch(quizStarted({ courseId, quiz: QUIZ, settings: { topic: null, count: 2 } }));

    store.dispatch(questionAdvanced({ courseId }));
    expect(store.getState().quiz.attempts.c1.current).toBe(0); // can't skip an unanswered question

    store.dispatch(optionChosen({ courseId, option: 1 }));
    store.dispatch(optionChosen({ courseId, option: 2 })); // an answer is final
    store.dispatch(questionAdvanced({ courseId }));
    store.dispatch(optionChosen({ courseId, option: 3 }));
    store.dispatch(questionAdvanced({ courseId }));

    const attempt = store.getState().quiz.attempts.c1;
    expect(attempt.answers).toEqual([1, 3]);
    expect(attempt.current).toBe(2); // finished
    expect(score(attempt)).toBe(1);
  });
});

describe("QuizView", () => {
  it("asks for a quiz on a topic, with the chosen number of questions", async () => {
    renderQuiz();
    await start("  cell energy ", "3");
    expect(await screen.findByText("Question 1 of 2")).toBeInTheDocument();
    expect(requests).toEqual([{ courseId: "c1", count: 3, topic: "cell energy" }]);
  });

  it("asks for the whole course when no topic is given", async () => {
    renderQuiz();
    await start();
    await screen.findByText("Question 1 of 2");
    expect(requests).toEqual([{ courseId: "c1", count: 5 }]);
  });

  it("marks a right answer, explains it, and opens its source", async () => {
    const { store } = renderQuiz();
    await start();
    await userEvent.click(await screen.findByRole("button", { name: /Mitochondrion/ }));

    expect(screen.getByRole("status")).toHaveTextContent("Correct. Cellular respiration happens in the mitochondria.");
    expect(screen.getByRole("button", { name: "Mitochondrion, correct answer" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next question" })).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Open source 1: bio_ch4_cells.pdf, p. 11" }));
    expect(store.getState().chat.focusedSource).toEqual(SOURCE);
  });

  it("shows the right answer after a wrong one, then the results", async () => {
    renderQuiz();
    await start();
    await userEvent.click(await screen.findByRole("button", { name: /Nucleus/ }));
    expect(screen.getByText("Not quite. The answer is B.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Nucleus, your answer" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Next question" }));
    await userEvent.click(await screen.findByRole("button", { name: /Proteins/ }));
    await userEvent.click(screen.getByRole("button", { name: "See results" }));

    expect(await screen.findByRole("heading", { name: "You got 1 of 2 right" })).toHaveFocus();
    const review = screen.getByRole("list", { name: "Your answers" });
    expect(within(review).getByLabelText("Wrong")).toBeInTheDocument();
    expect(within(review).getByLabelText("Right")).toBeInTheDocument();
  });

  it("answers from the keyboard", async () => {
    renderQuiz();
    await start();
    await screen.findByText("Question 1 of 2");
    await userEvent.keyboard("b");
    expect(screen.getByText("Correct")).toBeInTheDocument();
    await userEvent.keyboard("{Enter}"); // focus is on Next
    expect(await screen.findByText("Question 2 of 2")).toBeInTheDocument();
    await userEvent.keyboard("1");
    expect(screen.getByText("Correct")).toBeInTheDocument();
  });

  it("starts another quiz with the same settings from the results", async () => {
    renderQuiz();
    await start("cells", "3");
    for (const option of [/Mitochondrion/, /Proteins/]) {
      await userEvent.click(await screen.findByRole("button", { name: option }));
      await userEvent.click(screen.getByRole("button", { name: /Next question|See results/ }));
    }
    await userEvent.click(await screen.findByRole("button", { name: "Another quiz" }));
    await screen.findByText("Question 1 of 2");
    expect(requests).toEqual([
      { courseId: "c1", count: 3, topic: "cells" },
      { courseId: "c1", count: 3, topic: "cells" },
    ]);
  });

  it("explains in plain words when the questions couldn't be written", async () => {
    server.use(
      http.post(`${API}/learning-tools/quiz`, () =>
        HttpResponse.json({ detail: "The model's questions didn't pass the checks. Try again." }, { status: 502 }),
      ),
    );
    renderQuiz();
    await start();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Couldn't write good enough questions this time. Try again, or pick a topic.",
    );
  });

  it("shows the API's reason when a topic matches nothing", async () => {
    server.use(
      http.post(`${API}/learning-tools/quiz`, () =>
        HttpResponse.json(
          { detail: "Nothing in this course's documents matches that topic. Try different words." },
          { status: 422 },
        ),
      ),
    );
    renderQuiz();
    await start("football");
    expect(await screen.findByRole("alert")).toHaveTextContent("matches that topic");
    expect(screen.getByLabelText(/Topic/)).toHaveValue("football"); // kept, to edit
  });

  it("can be cancelled while the questions are being written", async () => {
    server.use(
      http.post(`${API}/learning-tools/quiz`, async () => {
        await delay("infinite");
        return HttpResponse.json(QUIZ);
      }),
    );
    renderQuiz();
    await start();
    expect(await screen.findByText(/Writing 5 questions from across your course/)).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(await screen.findByRole("button", { name: "Start quiz" })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("can't start until a document is ready", async () => {
    server.use(
      http.get(`${API}/documents`, () => HttpResponse.json([studyDocument({ processingStatus: "processing" })])),
    );
    renderQuiz();
    expect(await screen.findByText(/A quiz needs at least one ready document/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start quiz" })).toBeDisabled();
  });
});
