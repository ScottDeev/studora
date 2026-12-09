/** Codes that mean the user backed out on purpose: say nothing. */
const SILENT = new Set(["auth/popup-closed-by-user", "auth/cancelled-popup-request", "auth/user-cancelled"]);

const MESSAGES: Record<string, string> = {
  // One message for all three so the form never reveals whether an email has an account.
  "auth/invalid-credential": "That email and password don't match.",
  "auth/user-not-found": "That email and password don't match.",
  "auth/wrong-password": "That email and password don't match.",
  "auth/invalid-email": "Enter a valid email address.",
  "auth/email-already-in-use": "An account with this email already exists. Sign in instead.",
  "auth/weak-password": "Choose a stronger password (at least 8 characters).",
  "auth/too-many-requests": "Too many attempts. Wait a minute and try again.",
  "auth/network-request-failed": "Can't reach the sign-in service. Check your connection.",
  "auth/popup-blocked": "Your browser blocked the Google window. Allow pop-ups for this site and try again.",
  "auth/account-exists-with-different-credential":
    "This email already signs in another way. Use the method you signed up with.",
  "auth/operation-not-allowed": "This sign-in method isn't turned on for Studora yet.",
  "auth/user-disabled": "This account has been disabled.",
};

const FALLBACK = "Something went wrong signing you in. Try again.";

/** A user-facing message for a Firebase Auth error, or null when there's nothing to show. */
export function authErrorMessage(error: unknown): string | null {
  const code = (error as { code?: unknown } | null)?.code;
  if (typeof code !== "string") return FALLBACK;
  if (SILENT.has(code)) return null;
  return MESSAGES[code] ?? FALLBACK;
}
