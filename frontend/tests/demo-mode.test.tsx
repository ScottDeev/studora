import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AuthForm } from "@/components/auth/auth-form";
import { DEMO_TOKEN, DEMO_USER } from "@/lib/auth/demo";
import { getIdToken, signOut, watchUser } from "@/lib/firebase/auth";

// If demo mode ever reached Firebase, these would throw: the tests below prove it doesn't.
vi.mock("@/lib/firebase/client", () => ({
  getFirebaseAuth: () => {
    throw new Error("Firebase was called in demo mode");
  },
}));

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_DEMO_MODE", "true");
  window.localStorage.clear();
});
afterEach(() => vi.unstubAllEnvs());

describe("demo mode", () => {
  it("offers one button instead of the email and Google forms", () => {
    render(<AuthForm mode="register" />);
    expect(screen.getByRole("button", { name: "Continue as demo user" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Email")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /google/i })).not.toBeInTheDocument();
  });

  it("signs in and out without Firebase, sending the backend's development token", async () => {
    const seen: (string | null)[] = [];
    const stop = watchUser((user) => seen.push(user?.uid ?? null));
    expect(await getIdToken()).toBeNull();

    render(<AuthForm mode="login" />);
    await userEvent.click(screen.getByRole("button", { name: "Continue as demo user" }));
    expect(await getIdToken(true)).toBe(DEMO_TOKEN);
    expect(DEMO_TOKEN).toBe("dev:demo");

    await signOut();
    expect(await getIdToken()).toBeNull();
    expect(seen).toEqual([null, DEMO_USER.uid, null]);
    stop();
  });

  it("remembers the session across page loads", () => {
    window.localStorage.setItem("studora-demo-signed-in", "1");
    const seen: (string | null)[] = [];
    watchUser((user) => seen.push(user?.uid ?? null))();
    expect(seen).toEqual(["demo"]);
  });
});
