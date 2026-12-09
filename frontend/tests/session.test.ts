import { describe, expect, it } from "vitest";

import { initials } from "@/components/app/user-menu";
import { makeStore } from "@/lib/store";
import { signedIn, signedOut, toSessionUser } from "@/lib/store/session-slice";

const user = { uid: "u1", email: "ada@uni.edu", displayName: "Ada Lovelace", photoURL: null };

describe("session slice", () => {
  it("starts loading until Firebase reports", () => {
    expect(makeStore().getState().session).toEqual({ status: "loading", user: null });
  });

  it("stores a signed-in snapshot and clears it on sign-out", () => {
    const store = makeStore();
    store.dispatch(signedIn(user));
    expect(store.getState().session).toEqual({ status: "signedIn", user });
    store.dispatch(signedOut());
    expect(store.getState().session).toEqual({ status: "signedOut", user: null });
  });

  it("keeps only plain fields from the Firebase user", () => {
    const firebaseUser = { ...user, getIdToken: () => Promise.resolve("t"), providerData: [] };
    expect(toSessionUser(firebaseUser)).toEqual(user);
  });
});

describe("initials", () => {
  it.each([
    ["Ada Lovelace", "ada@uni.edu", "AL"],
    ["  ada  ", null, "A"],
    ["Mary Ann Evans", null, "MA"],
    [null, "zed@uni.edu", "Z"],
    [null, null, "?"],
  ])("%s / %s → %s", (name, email, expected) => {
    expect(initials(name, email)).toBe(expected);
  });
});
