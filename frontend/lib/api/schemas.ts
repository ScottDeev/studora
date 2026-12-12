import { z } from "zod";

/** The API sends timezone-aware ISO timestamps (UTC, "Z" or "+00:00"). */
const timestamp = z.iso.datetime({ offset: true });

export const courseSchema = z.object({
  id: z.string(),
  title: z.string(),
  description: z.string(),
  createdAt: timestamp,
  updatedAt: timestamp,
});
export type Course = z.infer<typeof courseSchema>;

/** What POST /courses accepts. Same limits as the API, so the form catches them first. */
export const courseInputSchema = z.object({
  title: z.string().trim().min(1, "Give the course a title.").max(120, "Keep the title under 120 characters."),
  description: z.string().trim().max(1000, "Keep the description under 1000 characters."),
});
export type CourseInput = z.infer<typeof courseInputSchema>;

export const processingStatusSchema = z.enum(["pending", "processing", "completed", "failed"]);
export type ProcessingStatus = z.infer<typeof processingStatusSchema>;

export const documentSchema = z.object({
  id: z.string(),
  courseId: z.string(),
  fileName: z.string(),
  fileSize: z.number(),
  processingStatus: processingStatusSchema,
  pageCount: z.number().nullable(),
  chunkCount: z.number().nullable(),
  error: z.string().nullable(),
  createdAt: timestamp,
  updatedAt: timestamp,
});
export type StudyDocument = z.infer<typeof documentSchema>;

export const conversationSchema = z.object({
  id: z.string(),
  courseId: z.string().nullable(),
  title: z.string(),
  createdAt: timestamp,
  updatedAt: timestamp,
});
export type Conversation = z.infer<typeof conversationSchema>;

/** A cited passage. `text` is "" for answers stored before the API kept passages. */
export const sourceSchema = z.object({
  number: z.number(),
  documentId: z.string(),
  documentName: z.string(),
  pageStart: z.number(),
  pageEnd: z.number(),
  text: z.string().default(""),
});
export type Source = z.infer<typeof sourceSchema>;

export const messageSchema = z.object({
  id: z.string(),
  role: z.enum(["user", "assistant"]),
  content: z.string(),
  createdAt: timestamp,
  sources: z.array(sourceSchema),
  abstained: z.boolean(),
  generalKnowledge: z.boolean(),
  invalidCitations: z.array(z.number()),
});
export type ChatMessage = z.infer<typeof messageSchema>;

export const conversationDetailSchema = conversationSchema.extend({ messages: z.array(messageSchema) });
export type ConversationDetail = z.infer<typeof conversationDetailSchema>;

/** The `done` event that closes a successful answer stream. */
export const doneEventSchema = z.object({
  conversationId: z.string(),
  abstained: z.boolean(),
  abstainReason: z.enum(["low_relevance", "not_in_sources"]).nullable(),
  generalKnowledge: z.boolean(),
  invalidCitations: z.array(z.number()),
});
export type DoneEvent = z.infer<typeof doneEventSchema>;

/** One checked multiple-choice question. `correctOption` indexes `options`; the API has already shuffled them. */
export const quizQuestionSchema = z.object({
  question: z.string(),
  options: z.array(z.string()).min(2),
  correctOption: z.number().int().nonnegative(),
  explanation: z.string(),
  sources: z.array(sourceSchema),
});
export type QuizQuestion = z.infer<typeof quizQuestionSchema>;

export const quizSchema = z.object({
  topic: z.string().nullable(),
  questions: z.array(quizQuestionSchema).min(1),
});
export type Quiz = z.infer<typeof quizSchema>;

/** What a quiz is made from: the whole course, or a topic in it. */
export type QuizSettings = { topic: string | null; count: number };

/** One checked flashcard: a prompt to recall from, and its answer (answer first, then brief context). */
export const flashcardSchema = z.object({
  front: z.string(),
  back: z.string(),
  sources: z.array(sourceSchema),
});
export type Flashcard = z.infer<typeof flashcardSchema>;

export const deckSchema = z.object({
  topic: z.string().nullable(),
  cards: z.array(flashcardSchema).min(1),
});
export type Deck = z.infer<typeof deckSchema>;

/**
 * A saved outline of a course or a topic in it: topics in reading order, their subtopics (each cited) and key
 * concepts. documentIds are the course's ready documents when it was made, to tell when it's out of date.
 */
export const outlineSubtopicSchema = z.object({
  title: z.string(),
  concepts: z.array(z.object({ term: z.string(), meaning: z.string() })),
  sources: z.array(sourceSchema),
});
export type OutlineSubtopic = z.infer<typeof outlineSubtopicSchema>;

export const outlineSchema = z.object({
  id: z.string(),
  topic: z.string().nullable(),
  documentIds: z.array(z.string()),
  createdAt: z.string(),
  topics: z.array(z.object({ title: z.string(), subtopics: z.array(outlineSubtopicSchema).min(1) })).min(1),
});
export type Outline = z.infer<typeof outlineSchema>;

/** An outline has no size to pick: only the whole course, or a topic in it. */
export type OutlineSettings = { topic: string | null };
