import { api } from "./client";
import { quizSchema, type QuizSettings } from "./schemas";

/** The API's question limit (backend app/api/learning_tools.py MAX_QUESTIONS). */
export const MAX_QUIZ_QUESTIONS = 10;

export const learningToolsApi = {
  quiz: (courseId: string, settings: QuizSettings, signal?: AbortSignal) =>
    api.post(
      "/learning-tools/quiz",
      { courseId, count: settings.count, ...(settings.topic ? { topic: settings.topic } : {}) },
      quizSchema,
      signal,
    ),
};
