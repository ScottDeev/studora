import { describe, expect, it } from "vitest";

import { deleteSummary } from "@/components/courses/delete-course-dialog";
import { countByCourse } from "@/lib/api/courses";
import { plural, timeAgo } from "@/lib/format";
import { makeStore } from "@/lib/store";
import { setCommandOpen, setCreateCourseOpen } from "@/lib/store/ui-slice";

const NOW = Date.parse("2026-12-09T12:00:00Z");

describe("timeAgo", () => {
  it.each([
    ["2026-12-09T11:59:30Z", "just now"],
    ["2026-12-09T11:55:00Z", "5 minutes ago"],
    ["2026-12-09T09:00:00Z", "3 hours ago"],
    ["2026-12-08T12:00:00Z", "yesterday"],
    ["2026-11-18T12:00:00Z", "3 weeks ago"],
    ["2025-12-01T12:00:00Z", "last year"],
  ])("%s → %s", (iso, expected) => {
    expect(timeAgo(iso, NOW)).toBe(expected);
  });
});

describe("plural", () => {
  it("adds an s except for one", () => {
    expect([0, 1, 2].map((n) => plural(n, "document"))).toEqual(["0 documents", "1 document", "2 documents"]);
  });
});

describe("countByCourse", () => {
  it("counts documents and course conversations per course", () => {
    const counts = countByCourse(
      [
        { courseId: "a", processingStatus: "completed" },
        { courseId: "a", processingStatus: "processing" },
        { courseId: "b", processingStatus: "pending" },
      ],
      [{ courseId: "a" }, { courseId: null }, { courseId: "c" }],
    );
    expect(Object.fromEntries(counts)).toEqual({
      a: { documents: 2, conversations: 1, processing: 1 },
      b: { documents: 1, conversations: 0, processing: 1 },
      c: { documents: 0, conversations: 1, processing: 0 },
    });
  });
});

describe("deleteSummary", () => {
  it("says exactly what will go", () => {
    expect(deleteSummary({ documents: 3, conversations: 1, processing: 0 })).toBe(
      "This deletes the course, its 3 documents and 1 conversation.",
    );
  });

  it("stays truthful before the counts load", () => {
    expect(deleteSummary(undefined)).toMatch(/all its documents and conversations/);
  });
});

describe("ui slice", () => {
  it("closes the palette when it hands over to the new-course dialog", () => {
    const store = makeStore();
    store.dispatch(setCommandOpen(true));
    store.dispatch(setCreateCourseOpen(true));
    expect(store.getState().ui).toMatchObject({ commandOpen: false, createCourseOpen: true });
  });
});
