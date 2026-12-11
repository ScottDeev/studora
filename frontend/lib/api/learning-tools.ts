import { api } from "./client";
import { deckSchema, quizSchema, type QuizSettings } from "./schemas";

/** The API's limits (backend app/api/learning_tools.py MAX_QUESTIONS, MAX_CARDS). */
export const MAX_QUIZ_QUESTIONS = 10;
export const MAX_DECK_CARDS = 20;

function body(courseId: string, settings: QuizSettings) {
  return { courseId, count: settings.count, ...(settings.topic ? { topic: settings.topic } : {}) };
}

export const learningToolsApi = {
  quiz: (courseId: string, settings: QuizSettings, signal?: AbortSignal) =>
    api.post("/learning-tools/quiz", body(courseId, settings), quizSchema, signal),
  flashcards: (courseId: string, settings: QuizSettings, signal?: AbortSignal) =>
    api.post("/learning-tools/flashcards", body(courseId, settings), deckSchema, signal),
};
