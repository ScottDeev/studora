import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthForm } from "@/components/auth/auth-form";
import { registerWithEmail, signInWithEmail, signInWithGoogle } from "@/lib/firebase/auth";

vi.mock("@/lib/firebase/auth", () => ({
  signInWithEmail: vi.fn(),
  registerWithEmail: vi.fn(),
  signInWithGoogle: vi.fn(),
}));

beforeEach(() => vi.clearAllMocks());

async function fill(email: string, password: string) {
  if (email) await userEvent.type(screen.getByLabelText("Email"), email);
  if (password) await userEvent.type(screen.getByLabelText("Password"), password);
}

describe("AuthForm", () => {
  it("checks the fields before calling Firebase", async () => {
    render(<AuthForm mode="login" />);
    await fill("not-an-email", "");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();
    expect(signInWithEmail).not.toHaveBeenCalled();
  });

  it("asks for a longer password when registering", async () => {
    render(<AuthForm mode="register" />);
    await fill("ada@uni.edu", "short");
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Use at least 8 characters.")).toBeInTheDocument();
    expect(registerWithEmail).not.toHaveBeenCalled();
  });

  it("signs in and stays busy until the page moves on", async () => {
    vi.mocked(signInWithEmail).mockResolvedValue({} as never);
    render(<AuthForm mode="login" />);
    await fill("ada@uni.edu", "correct horse");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(signInWithEmail).toHaveBeenCalledWith("ada@uni.edu", "correct horse");
    expect(screen.getByRole("button", { name: "Sign in" })).toBeDisabled();
  });

  it("shows a friendly error and lets the user try again", async () => {
    vi.mocked(signInWithEmail).mockRejectedValue({ code: "auth/invalid-credential" });
    render(<AuthForm mode="login" />);
    await fill("ada@uni.edu", "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("That email and password don't match.");
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });

  it("says nothing when the Google window is closed", async () => {
    vi.mocked(signInWithGoogle).mockRejectedValue({ code: "auth/popup-closed-by-user" });
    render(<AuthForm mode="login" />);
    await userEvent.click(screen.getByRole("button", { name: "Continue with Google" }));
    expect(signInWithGoogle).toHaveBeenCalledOnce();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue with Google" })).toBeEnabled();
  });

  it("toggles password visibility", async () => {
    render(<AuthForm mode="login" />);
    const password = screen.getByLabelText("Password");
    expect(password).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(password).toHaveAttribute("type", "text");
  });
});
