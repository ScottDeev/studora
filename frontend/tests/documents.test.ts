import { describe, expect, it } from "vitest";

import { documentDetail } from "@/components/documents/document-rows";
import { pollWhileProcessing } from "@/lib/api/courses";
import { formatBytes } from "@/lib/format";
import { rejectReason } from "@/lib/uploads/validate";

import { document } from "./fixtures";

describe("rejectReason", () => {
  const file = (name: string, size: number, type = "") => ({ name, size, type });

  it("accepts a PDF by type or by extension", () => {
    expect(rejectReason(file("notes", 10, "application/pdf"))).toBeNull();
    expect(rejectReason(file("NOTES.PDF", 10))).toBeNull();
  });

  it("refuses other types, empty files and files over 20 MB", () => {
    expect(rejectReason(file("notes.docx", 10))).toMatch(/isn't a PDF/);
    expect(rejectReason(file("a.pdf", 0))).toBe("a.pdf is empty.");
    expect(rejectReason(file("a.pdf", 20 * 1024 * 1024))).toBeNull();
    expect(rejectReason(file("a.pdf", 20 * 1024 * 1024 + 1))).toBe("a.pdf is larger than 20 MB.");
  });
});

describe("pollWhileProcessing", () => {
  it("polls every 2 s while anything is pending or processing, and stops when all settle", () => {
    expect(pollWhileProcessing([document(), document({ processingStatus: "processing" })])).toBe(2000);
    expect(pollWhileProcessing([document({ processingStatus: "pending" })])).toBe(2000);
    expect(pollWhileProcessing([document(), document({ processingStatus: "failed" })])).toBe(false);
    expect(pollWhileProcessing(undefined)).toBe(false);
  });
});

describe("documentDetail", () => {
  it("shows pages and size when ready", () => {
    expect(documentDetail(document({ pageCount: 32, fileSize: 2_400_000 }))).toBe("32 pages · 2.3 MB");
  });

  it("shows the API's reason when processing failed", () => {
    const failed = document({ processingStatus: "failed", error: "scan.pdf has no extractable text" });
    expect(documentDetail(failed)).toBe("scan.pdf has no extractable text");
  });

  it("says what's happening while in progress", () => {
    expect(documentDetail(document({ processingStatus: "processing" }))).toBe("Reading and indexing…");
    expect(documentDetail(document({ processingStatus: "pending" }))).toBe("Waiting to be processed");
  });
});

describe("formatBytes", () => {
  it.each([
    [512, "512 B"],
    [820 * 1024, "820 KB"],
    [4.2 * 1024 * 1024, "4.2 MB"],
    [15 * 1024 * 1024, "15 MB"],
  ])("%d → %s", (bytes, expected) => {
    expect(formatBytes(bytes)).toBe(expected);
  });
});
