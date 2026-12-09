import { describe, expect, it } from "vitest";

import { shouldRetry } from "@/lib/query/client";

describe("shouldRetry", () => {
  it("never retries client errors: asking again won't change a 404 or a 422", () => {
    expect(shouldRetry(0, { status: 404 })).toBe(false);
    expect(shouldRetry(0, { status: 422 })).toBe(false);
  });

  it("retries server and network errors twice", () => {
    expect(shouldRetry(0, { status: 503 })).toBe(true);
    expect(shouldRetry(1, new TypeError("Failed to fetch"))).toBe(true);
    expect(shouldRetry(2, { status: 503 })).toBe(false);
  });
});
