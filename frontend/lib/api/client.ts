import { publicEnv } from "@/lib/env";
import { getIdToken, signOut } from "@/lib/firebase/auth";

import { createApiClient } from "./http";

/** The app's API client: Firebase ID token on every request; signs out if the API rejects a fresh one. */
export const api = createApiClient({
  baseUrl: () => publicEnv().apiUrl,
  getToken: getIdToken,
  onUnauthorized: signOut,
});
