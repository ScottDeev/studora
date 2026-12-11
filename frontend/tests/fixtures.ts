import type { Conversation, StudyDocument } from "@/lib/api/schemas";

export function document(overrides: Partial<StudyDocument> = {}): StudyDocument {
  return {
    id: "d1",
    courseId: "c1",
    fileName: "bio_ch4_cells.pdf",
    fileSize: 2_400_000,
    processingStatus: "completed",
    pageCount: 32,
    chunkCount: 47,
    error: null,
    createdAt: "2026-12-08T10:00:00Z",
    updatedAt: "2026-12-08T10:00:00Z",
    ...overrides,
  };
}

export function conversation(overrides: Partial<Conversation> = {}): Conversation {
  return {
    id: "conv1",
    courseId: "c1",
    title: "What makes ATP?",
    createdAt: "2026-12-08T10:00:00Z",
    updatedAt: "2026-12-08T10:00:00Z",
    ...overrides,
  };
}
