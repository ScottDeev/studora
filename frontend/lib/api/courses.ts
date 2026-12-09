import { z } from "zod";

import { api } from "./client";
import {
  conversationSchema,
  courseSchema,
  documentSchema,
  type Conversation,
  type CourseInput,
  type StudyDocument,
} from "./schemas";

const path = (id: string) => `/courses/${encodeURIComponent(id)}`;
const byCourse = (base: string, courseId?: string) =>
  courseId ? `${base}?courseId=${encodeURIComponent(courseId)}` : base;

export const coursesApi = {
  list: (signal?: AbortSignal) => api.get("/courses", z.array(courseSchema), signal),
  get: (id: string, signal?: AbortSignal) => api.get(path(id), courseSchema, signal),
  create: (input: CourseInput) => api.post("/courses", input, courseSchema),
  remove: (id: string) => api.delete(path(id)),
};

export const documentsApi = {
  list: (courseId?: string, signal?: AbortSignal) =>
    api.get(byCourse("/documents", courseId), z.array(documentSchema), signal),
};

export const conversationsApi = {
  list: (courseId?: string, signal?: AbortSignal) =>
    api.get(byCourse("/conversations", courseId), z.array(conversationSchema), signal),
};

export type CourseCounts = { documents: number; conversations: number };

/** Documents and conversations per course, from the two full lists (one request each, not one per course). */
export function countByCourse(
  documents: Pick<StudyDocument, "courseId">[],
  conversations: Pick<Conversation, "courseId">[],
): Map<string, CourseCounts> {
  const counts = new Map<string, CourseCounts>();
  const entry = (courseId: string) => {
    let found = counts.get(courseId);
    if (!found) counts.set(courseId, (found = { documents: 0, conversations: 0 }));
    return found;
  };
  for (const document of documents) entry(document.courseId).documents++;
  for (const conversation of conversations) if (conversation.courseId) entry(conversation.courseId).conversations++;
  return counts;
}
