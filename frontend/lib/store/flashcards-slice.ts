import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

import type { Deck, Flashcard, QuizSettings } from "@/lib/api/schemas";

export type Mark = "knew" | "learning";

/**
 * A flashcard session, per course. Each round goes through some of the cards; after it, the ones
 * still being learned can be reviewed again, which is what makes flashcards work.
 */
export type DeckSession = {
  topic: string | null;
  cards: Flashcard[];
  /** The latest mark for each card, null until it's been marked. */
  marks: (Mark | null)[];
  /** The cards in this round, as indices into `cards`. */
  round: number[];
  /** How far through the round; equal to round.length once it's finished. */
  position: number;
  flipped: boolean;
  /** 1 for the first pass, 2 for the first review, and so on. */
  roundNumber: number;
};

export type FlashcardsState = {
  sessions: Record<string, DeckSession>;
  settings: Record<string, QuizSettings>;
};

const initialState: FlashcardsState = { sessions: {}, settings: {} };

type ForCourse<T = object> = PayloadAction<{ courseId: string } & T>;

export const flashcardsSlice = createSlice({
  name: "flashcards",
  initialState,
  reducers: {
    deckStarted(state, action: ForCourse<{ deck: Deck; settings: QuizSettings }>) {
      const { courseId, deck, settings } = action.payload;
      state.sessions[courseId] = {
        topic: deck.topic,
        cards: deck.cards,
        marks: deck.cards.map(() => null),
        round: deck.cards.map((_, index) => index),
        position: 0,
        flipped: false,
        roundNumber: 1,
      };
      state.settings[courseId] = settings;
    },
    cardFlipped(state, action: ForCourse) {
      const session = state.sessions[action.payload.courseId];
      if (session && session.position < session.round.length) session.flipped = true;
    },
    /** Marking is only possible once the answer has been seen, and moves on to the next card. */
    cardMarked(state, action: ForCourse<{ mark: Mark }>) {
      const session = state.sessions[action.payload.courseId];
      if (!session || !session.flipped || session.position >= session.round.length) return;
      session.marks[session.round[session.position]] = action.payload.mark;
      session.position += 1;
      session.flipped = false;
    },
    /** Another round with only the cards still being learned. */
    reviewStarted(state, action: ForCourse) {
      const session = state.sessions[action.payload.courseId];
      if (!session) return;
      const learning = session.round.filter((index) => session.marks[index] === "learning");
      if (!learning.length) return;
      session.round = learning;
      session.position = 0;
      session.flipped = false;
      session.roundNumber += 1;
    },
    deckEnded(state, action: ForCourse) {
      delete state.sessions[action.payload.courseId];
    },
  },
});

export const { deckStarted, cardFlipped, cardMarked, reviewStarted, deckEnded } = flashcardsSlice.actions;

/** The cards in the finished round, split by how they were marked. */
export function roundResult(session: DeckSession): { knew: number[]; learning: number[] } {
  return {
    knew: session.round.filter((index) => session.marks[index] === "knew"),
    learning: session.round.filter((index) => session.marks[index] === "learning"),
  };
}
