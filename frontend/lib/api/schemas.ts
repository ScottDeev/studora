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
