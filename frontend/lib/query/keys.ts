/**
 * Every query key in one place, so invalidation can't drift from the queries it targets.
 * Each resource has an `all` prefix: invalidating it refreshes every list and detail under it.
 */
export const queryKeys = {
  me: ["me"] as const,
  usage: ["me", "usage"] as const,
  feedbackStatus: ["feedback", "status"] as const,
  courses: {
    all: ["courses"] as const,
    list: () => [...queryKeys.courses.all, "list"] as const,
    detail: (id: string) => [...queryKeys.courses.all, "detail", id] as const,
  },
  documents: {
    all: ["documents"] as const,
    list: (courseId?: string) => [...queryKeys.documents.all, "list", courseId ?? "all"] as const,
  },
  conversations: {
    all: ["conversations"] as const,
    list: (courseId?: string) => [...queryKeys.conversations.all, "list", courseId ?? "all"] as const,
    detail: (id: string) => [...queryKeys.conversations.all, "detail", id] as const,
  },
  outlines: {
    all: ["outlines"] as const,
    list: (courseId: string) => [...queryKeys.outlines.all, "list", courseId] as const,
  },
};
