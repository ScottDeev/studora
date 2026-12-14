import { z } from "zod";

import { api } from "./client";
import {
  conversationDetailSchema,
  conversationSchema,
  courseSchema,
  documentSchema,
  type Conversation,
  type CourseInput,
  type StudyDocument,
} from "./schemas";

/** Still on its way to "completed" or "failed": worth polling for. */
export function isInProgress(document: Pick<StudyDocument, "processingStatus">): boolean {
  return document.processingStatus === "pending" || document.processingStatus === "processing";
}

/** Poll every 2 s while anything is in progress; stop once everything has settled. */
export function pollWhileProcessing(documents: Pick<StudyDocument, "processingStatus">[] | undefined): number | false {
  return documents?.some(isInProgress) ? 2000 : false;
}

const path = (id: string) => `/courses/${encodeURIComponent(id)}`;
const byCourse = (base: string, courseId?: string) =>
  courseId ? `${base}?courseId=${encodeURIComponent(courseId)}` : base;

export const coursesApi = {
  list: (signal?: AbortSignal) => api.get("/courses", z.array(courseSchema), signal),
  get: (id: string, signal?: AbortSignal) => api.get(path(id), courseSchema, signal),
  create: (input: CourseInput) => api.post("/courses", input, courseSchema),
  update: (id: string, input: CourseInput) => api.patch(path(id), input, courseSchema),
  remove: (id: string) => api.delete(path(id)),
};

export const documentsApi = {
  list: (courseId?: string, signal?: AbortSignal) =>
    api.get(byCourse("/documents", courseId), z.array(documentSchema), signal),
  remove: (id: string) => api.delete(`/documents/${encodeURIComponent(id)}`),
};

export const conversationsApi = {
  list: (courseId?: string, signal?: AbortSignal) =>
    api.get(byCourse("/conversations", courseId), z.array(conversationSchema), signal),
  get: (id: string, signal?: AbortSignal) =>
    api.get(`/conversations/${encodeURIComponent(id)}`, conversationDetailSchema, signal),
  remove: (id: string) => api.delete(`/conversations/${encodeURIComponent(id)}`),
};

export type CourseCounts = { documents: number; conversations: number; processing: number };

/** Documents and conversations per course, from the two full lists (one request each, not one per course). */
export function countByCourse(
  documents: Pick<StudyDocument, "courseId" | "processingStatus">[],
  conversations: Pick<Conversation, "courseId">[],
): Map<string, CourseCounts> {
  const counts = new Map<string, CourseCounts>();
  const entry = (courseId: string) => {
    let found = counts.get(courseId);
    if (!found) counts.set(courseId, (found = { documents: 0, conversations: 0, processing: 0 }));
    return found;
  };
  for (const document of documents) {
    const course = entry(document.courseId);
    course.documents++;
    if (isInProgress(document)) course.processing++;
  }
  for (const conversation of conversations) if (conversation.courseId) entry(conversation.courseId).conversations++;
  return counts;
}
