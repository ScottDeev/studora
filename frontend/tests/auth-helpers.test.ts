import { describe, expect, it } from "vitest";

import { HOME_PATH, loginHref, safeNextPath } from "@/lib/auth/next-path";
import { authErrorMessage } from "@/lib/firebase/errors";

describe("safeNextPath", () => {
  it.each([
    ["/courses/abc", "/courses/abc"],
    ["/courses/abc?c=1", "/courses/abc?c=1"],
    [null, HOME_PATH],
    ["", HOME_PATH],
    ["https://evil.example", HOME_PATH],
    ["//evil.example", HOME_PATH],
    ["/\\evil.example", HOME_PATH],
    ["javascript:alert(1)", HOME_PATH],
  ])("%s → %s", (raw, expected) => {
    expect(safeNextPath(raw)).toBe(expected);
  });
});

describe("loginHref", () => {
  it("brings the user back to where they were", () => {
    expect(loginHref("/courses/abc")).toBe("/login?next=%2Fcourses%2Fabc");
  });

  it("keeps the URL clean for the default destination", () => {
    expect(loginHref(HOME_PATH)).toBe("/login");
  });
});

describe("authErrorMessage", () => {
  it("gives one message for every wrong-credential code, so accounts can't be probed", () => {
    const messages = ["auth/invalid-credential", "auth/user-not-found", "auth/wrong-password"].map((code) =>
      authErrorMessage({ code }),
    );
    expect(new Set(messages).size).toBe(1);
  });

  it("stays quiet when the user closes the Google window", () => {
    expect(authErrorMessage({ code: "auth/popup-closed-by-user" })).toBeNull();
  });

  it("falls back to a generic message for unknown errors", () => {
    expect(authErrorMessage({ code: "auth/something-new" })).toMatch(/something went wrong/i);
    expect(authErrorMessage(new Error("boom"))).toMatch(/something went wrong/i);
  });
});
