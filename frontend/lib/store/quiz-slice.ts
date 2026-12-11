import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

import type { Quiz, QuizQuestion, QuizSettings } from "@/lib/api/schemas";

/**
 * A quiz in progress, per course. Client state: the questions are generated once and never refetched,
 * and keeping them here means switching to chat and back doesn't lose your place.
 */
export type QuizAttempt = {
  topic: string | null;
  questions: QuizQuestion[];
  /** The option chosen for each question, null until answered. */
  answers: (number | null)[];
  /** The question on screen; equal to questions.length once the quiz is finished. */
  current: number;
};

export type QuizState = {
  attempts: Record<string, QuizAttempt>;
  /** The last settings used per course, so "another quiz" and the setup form start from them. */
  settings: Record<string, QuizSettings>;
};

const initialState: QuizState = { attempts: {}, settings: {} };

type ForCourse<T = object> = PayloadAction<{ courseId: string } & T>;

export const quizSlice = createSlice({
  name: "quiz",
  initialState,
  reducers: {
    quizStarted(state, action: ForCourse<{ quiz: Quiz; settings: QuizSettings }>) {
      const { courseId, quiz, settings } = action.payload;
      state.attempts[courseId] = {
        topic: quiz.topic,
        questions: quiz.questions,
        answers: quiz.questions.map(() => null),
        current: 0,
      };
      state.settings[courseId] = settings;
    },
    /** An answer is final: choosing again after the feedback has shown does nothing. */
    optionChosen(state, action: ForCourse<{ option: number }>) {
      const attempt = state.attempts[action.payload.courseId];
      if (!attempt || attempt.current >= attempt.questions.length) return;
      if (attempt.answers[attempt.current] !== null) return;
      attempt.answers[attempt.current] = action.payload.option;
    },
    /** On to the next question (or the results), once the current one is answered. */
    questionAdvanced(state, action: ForCourse) {
      const attempt = state.attempts[action.payload.courseId];
      if (!attempt || attempt.answers[attempt.current] === null) return;
      attempt.current = Math.min(attempt.current + 1, attempt.questions.length);
    },
    quizEnded(state, action: ForCourse) {
      delete state.attempts[action.payload.courseId];
    },
  },
});

export const { quizStarted, optionChosen, questionAdvanced, quizEnded } = quizSlice.actions;

/** How many questions were answered correctly. */
export function score(attempt: QuizAttempt): number {
  return attempt.questions.filter((question, index) => attempt.answers[index] === question.correctOption).length;
}
