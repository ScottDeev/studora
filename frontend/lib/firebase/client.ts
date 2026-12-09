import { getApp, getApps, initializeApp } from "firebase/app";
import { getAuth, type Auth } from "firebase/auth";

import { publicEnv } from "@/lib/env";

/** The browser's Firebase Auth instance, created on first use (never at import, so server builds don't need config). */
export function getFirebaseAuth(): Auth {
  const app = getApps().length ? getApp() : initializeApp(publicEnv().firebase);
  return getAuth(app);
}
