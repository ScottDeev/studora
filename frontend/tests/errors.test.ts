import { describe, expect, it } from "vitest";
import { z } from "zod";

import { describeError } from "@/lib/api/errors";
import { ApiError, UNREACHABLE } from "@/lib/api/http";

describe("describeError", () => {
  it("explains a lost connection without blaming a server", () => {
    expect(describeError(new ApiError(0, UNREACHABLE))).toEqual({
      kind: "offline",
      title: "Can't connect to Studora",
      description: "Check your internet connection and try again.",
    });
  });

  it("never shows server internals", () => {
    const friendly = describeError(new ApiError(500, "KeyError: 'owner_id' in firestore.py"));
    expect(friendly.kind).toBe("server");
    expect(JSON.stringify(friendly)).not.toContain("firestore");
  });

  it("passes the API's own message through for request errors", () => {
    expect(describeError(new ApiError(413, "PDF is larger than 20 MB"))).toMatchObject({
      kind: "request",
      description: "PDF is larger than 20 MB",
    });
    expect(describeError(new ApiError(404, "Course not found")).kind).toBe("notFound");
    expect(describeError(new ApiError(429, "Daily limit reached")).kind).toBe("rateLimited");
  });

  it("falls back for anything that isn't an API error", () => {
    expect(describeError(new z.ZodError([])).title).toBe("Something went wrong");
    expect(describeError("boom").kind).toBe("unknown");
  });
});
