import { z } from "zod";

import { api } from "./client";
import { deckSchema, outlineSchema, quizSchema, type OutlineSettings, type QuizSettings } from "./schemas";

/** The API's limits (backend app/api/learning_tools.py MAX_QUESTIONS, MAX_CARDS). */
export const MAX_QUIZ_QUESTIONS = 10;
export const MAX_DECK_CARDS = 20;

function body(courseId: string, settings: OutlineSettings & { count?: number }) {
  return {
    courseId,
    ...(settings.count !== undefined ? { count: settings.count } : {}),
    ...(settings.topic ? { topic: settings.topic } : {}),
  };
}

export const learningToolsApi = {
  quiz: (courseId: string, settings: QuizSettings, signal?: AbortSignal) =>
    api.post("/learning-tools/quiz", body(courseId, settings), quizSchema, signal),
  flashcards: (courseId: string, settings: QuizSettings, signal?: AbortSignal) =>
    api.post("/learning-tools/flashcards", body(courseId, settings), deckSchema, signal),
  /** Makes an outline and saves it in place of the last one for the same topic (or the whole course). */
  outline: (courseId: string, settings: OutlineSettings, signal?: AbortSignal) =>
    api.post("/learning-tools/outline", body(courseId, settings), outlineSchema, signal),
  outlines: (courseId: string, signal?: AbortSignal) =>
    api.get(`/learning-tools/outlines?courseId=${encodeURIComponent(courseId)}`, z.array(outlineSchema), signal),
  removeOutline: (id: string) => api.delete(`/learning-tools/outlines/${encodeURIComponent(id)}`),
};
