"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Eye, EyeOff } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { GoogleIcon } from "@/components/auth/google-icon";
import { Button } from "@/components/ui/button";
import { Field, FieldError, FieldGroup, FieldLabel, FieldSeparator } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { isDemoMode, signInAsDemo } from "@/lib/auth/demo";
import { registerWithEmail, signInWithEmail, signInWithGoogle } from "@/lib/firebase/auth";
import { authErrorMessage } from "@/lib/firebase/errors";

export type AuthMode = "login" | "register";

const email = z.email("Enter a valid email address.");

const schemas = {
  login: z.object({ email, password: z.string().min(1, "Enter your password.") }),
  register: z.object({ email, password: z.string().min(8, "Use at least 8 characters.") }),
};

type Values = z.infer<(typeof schemas)["login"]>;

const COPY = {
  login: {
    title: "Welcome back",
    subtitle: "Sign in to pick up where you left off.",
    submit: "Sign in",
    switchText: "New to Studora?",
    switchLink: { href: "/register", label: "Create an account" },
  },
  register: {
    title: "Create your account",
    subtitle: "Upload your course PDFs and start asking questions.",
    submit: "Create account",
    switchText: "Already have an account?",
    switchLink: { href: "/login", label: "Sign in" },
  },
} as const;

/**
 * Sign in or sign up. On success it does nothing itself: Firebase's auth state changes,
 * and GuestRedirect moves the user on. So the buttons stay busy until the page changes.
 */
export function AuthForm({ mode }: { mode: AuthMode }) {
  return isDemoMode() ? <DemoSignIn /> : <FirebaseAuthForm mode={mode} />;
}

/** Local demo mode: no account and no Firebase, one click in. Same page for sign-in and sign-up. */
function DemoSignIn() {
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold tracking-tight">Try Studora</h1>
        <p className="text-muted-foreground">
          This copy runs in local demo mode: no account needed. Your courses and chats are kept in the backend&apos;s
          memory, so restarting the backend clears them.
        </p>
      </div>
      {/* GuestRedirect moves the user on once the session changes. */}
      <Button type="button" size="lg" onClick={signInAsDemo}>
        Continue as demo user
      </Button>
    </div>
  );
}

function FirebaseAuthForm({ mode }: { mode: AuthMode }) {
  const copy = COPY[mode];
  const [formError, setFormError] = useState<string | null>(null);
  const [googlePending, setGooglePending] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const form = useForm<Values>({
    resolver: zodResolver(schemas[mode]),
    defaultValues: { email: "", password: "" },
  });
  const { errors, isSubmitting, isSubmitSuccessful } = form.formState;
  const emailPending = isSubmitting || isSubmitSuccessful;
  const busy = emailPending || googlePending;

  const onSubmit = form.handleSubmit(async ({ email, password }) => {
    setFormError(null);
    try {
      await (mode === "login" ? signInWithEmail(email, password) : registerWithEmail(email, password));
    } catch (error) {
      setFormError(authErrorMessage(error));
      throw error; // keeps isSubmitSuccessful false so the button comes back
    }
  });

  async function onGoogle() {
    setFormError(null);
    setGooglePending(true);
    try {
      await signInWithGoogle();
    } catch (error) {
      setFormError(authErrorMessage(error));
      setGooglePending(false);
    }
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold tracking-tight">{copy.title}</h1>
        <p className="text-muted-foreground">{copy.subtitle}</p>
      </div>

      <FieldGroup>
        <Button type="button" variant="outline" size="lg" onClick={onGoogle} disabled={busy} aria-busy={googlePending}>
          {googlePending ? <Spinner aria-hidden /> : <GoogleIcon className="size-4" />}
          Continue with Google
        </Button>

        <FieldSeparator>or with email</FieldSeparator>

        <form noValidate onSubmit={(event) => onSubmit(event).catch(() => {})} className="contents">
          <Field data-invalid={!!errors.email || undefined}>
            <FieldLabel htmlFor="email">Email</FieldLabel>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              placeholder="you@university.edu"
              aria-invalid={!!errors.email}
              disabled={busy}
              {...form.register("email")}
            />
            <FieldError errors={[errors.email]} />
          </Field>

          <Field data-invalid={!!errors.password || undefined}>
            <FieldLabel htmlFor="password">Password</FieldLabel>
            <div className="relative">
              <Input
                id="password"
                type={showPassword ? "text" : "password"}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                aria-invalid={!!errors.password}
                disabled={busy}
                className="pr-10"
                {...form.register("password")}
              />
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                className="absolute top-1/2 right-1 -translate-y-1/2 text-muted-foreground"
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                onClick={() => setShowPassword((shown) => !shown)}
              >
                {showPassword ? <EyeOff /> : <Eye />}
              </Button>
            </div>
            <FieldError errors={[errors.password]} />
          </Field>

          {formError && (
            <p role="alert" className="text-sm text-destructive">
              {formError}
            </p>
          )}

          <Button type="submit" size="lg" disabled={busy} aria-busy={emailPending}>
            {emailPending && <Spinner aria-hidden />}
            {copy.submit}
          </Button>
        </form>
      </FieldGroup>

      <p className="text-sm text-muted-foreground">
        {copy.switchText}{" "}
        <Link
          href={copy.switchLink.href}
          className="font-medium text-foreground underline-offset-4 hover:text-primary hover:underline"
        >
          {copy.switchLink.label}
        </Link>
      </p>
    </div>
  );
}
