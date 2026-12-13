import {
  createUserWithEmailAndPassword,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut as firebaseSignOut,
  type User,
} from "firebase/auth";

import { demoUser, DEMO_TOKEN, isDemoMode, signOutOfDemo, watchDemoUser } from "@/lib/auth/demo";
import { toSessionUser, type SessionUser } from "@/lib/store/session-slice";

import { getFirebaseAuth } from "./client";

// Every caller signs out, reads tokens and watches the user through here, so demo mode (lib/auth/demo.ts)
// is handled in one place and Firebase is never touched while it's on.

export async function signInWithEmail(email: string, password: string): Promise<User> {
  const { user } = await signInWithEmailAndPassword(getFirebaseAuth(), email, password);
  return user;
}

export async function registerWithEmail(email: string, password: string): Promise<User> {
  const { user } = await createUserWithEmailAndPassword(getFirebaseAuth(), email, password);
  return user;
}

export async function signInWithGoogle(): Promise<User> {
  const provider = new GoogleAuthProvider();
  provider.setCustomParameters({ prompt: "select_account" });
  const { user } = await signInWithPopup(getFirebaseAuth(), provider);
  return user;
}

export async function signOut(): Promise<void> {
  if (isDemoMode()) return signOutOfDemo();
  await firebaseSignOut(getFirebaseAuth());
}

/** The current user's ID token, or null when signed out. `forceRefresh` skips the cached token. */
export async function getIdToken(forceRefresh = false): Promise<string | null> {
  if (isDemoMode()) return demoUser() ? DEMO_TOKEN : null;
  const user = getFirebaseAuth().currentUser;
  return user ? user.getIdToken(forceRefresh) : null;
}

/** Called now with the signed-in user (or null), then on every change. Returns the unsubscribe function. */
export function watchUser(listener: (user: SessionUser | null) => void): () => void {
  if (isDemoMode()) return watchDemoUser(listener);
  return onAuthStateChanged(getFirebaseAuth(), (user) => listener(user ? toSessionUser(user) : null));
}
