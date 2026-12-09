import { render, screen } from "@testing-library/react";
import { Provider } from "react-redux";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthGate } from "@/components/auth/auth-gate";
import { GuestRedirect } from "@/components/auth/guest-redirect";
import { makeStore } from "@/lib/store";
import type { SessionState } from "@/lib/store/session-slice";

const replace = vi.fn();
let pathname = "/courses/abc";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  usePathname: () => pathname,
}));

beforeEach(() => {
  replace.mockClear();
  pathname = "/courses/abc";
  window.history.replaceState(null, "", "/");
});

const ada = { uid: "u1", email: "ada@uni.edu", displayName: null, photoURL: null };

function renderWith(session: SessionState, ui: React.ReactNode) {
  render(<Provider store={makeStore({ session })}>{ui}</Provider>);
}

const gate = (
  <AuthGate fallback={<p>loading</p>}>
    <p>secret</p>
  </AuthGate>
);

describe("AuthGate", () => {
  it("shows the fallback while Firebase restores the session", () => {
    renderWith({ status: "loading", user: null }, gate);
    expect(screen.getByText("loading")).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });

  it("sends a signed-out user to sign in, remembering where they were", () => {
    renderWith({ status: "signedOut", user: null }, gate);
    expect(screen.queryByText("secret")).not.toBeInTheDocument();
    expect(replace).toHaveBeenCalledWith("/login?next=%2Fcourses%2Fabc");
  });

  it("shows the page to a signed-in user", () => {
    renderWith({ status: "signedIn", user: ada }, gate);
    expect(screen.getByText("secret")).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });
});

describe("GuestRedirect", () => {
  it("does nothing for a signed-out visitor", () => {
    renderWith({ status: "signedOut", user: null }, <GuestRedirect />);
    expect(replace).not.toHaveBeenCalled();
  });

  it("moves a signed-in user to the page they came for", () => {
    window.history.replaceState(null, "", "/login?next=%2Fcourses%2Fabc");
    renderWith({ status: "signedIn", user: ada }, <GuestRedirect />);
    expect(replace).toHaveBeenCalledWith("/courses/abc");
  });

  it("ignores an off-site next", () => {
    window.history.replaceState(null, "", "/login?next=https%3A%2F%2Fevil.example");
    renderWith({ status: "signedIn", user: ada }, <GuestRedirect />);
    expect(replace).toHaveBeenCalledWith("/dashboard");
  });
});
