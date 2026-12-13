import type { SessionUser } from "@/lib/store/session-slice";

/**
 * Local demo mode (NEXT_PUBLIC_DEMO_MODE=true): run Studora without a Firebase project.
 *
 * The "session" is a flag in localStorage, and the API is called with the backend's development token
 * `dev:demo`. The backend accepts those only with AUTH_MODE=dev, which it refuses when ENVIRONMENT=production,
 * so demo mode can't open a door in a deployment. Read per call, not at import, so tests can switch it.
 */
export function isDemoMode(): boolean {
  return process.env.NEXT_PUBLIC_DEMO_MODE === "true";
}

export const DEMO_USER: SessionUser = {
  uid: "demo",
  email: "demo@studora.local",
  displayName: "Demo user",
  photoURL: null,
};
export const DEMO_TOKEN = `dev:${DEMO_USER.uid}`;

const STORAGE_KEY = "studora-demo-signed-in";
const listeners = new Set<(user: SessionUser | null) => void>();

export function demoUser(): SessionUser | null {
  return typeof window !== "undefined" && window.localStorage.getItem(STORAGE_KEY) === "1" ? DEMO_USER : null;
}

function setSignedIn(signedIn: boolean) {
  if (signedIn) window.localStorage.setItem(STORAGE_KEY, "1");
  else window.localStorage.removeItem(STORAGE_KEY);
  listeners.forEach((listener) => listener(demoUser()));
}

export const signInAsDemo = () => setSignedIn(true);
export const signOutOfDemo = () => setSignedIn(false);

/** Like Firebase's onAuthStateChanged: called now with the current user, then on every change. */
export function watchDemoUser(listener: (user: SessionUser | null) => void): () => void {
  listeners.add(listener);
  listener(demoUser());
  return () => listeners.delete(listener);
}
