import { z } from "zod";

import { isDemoMode } from "@/lib/auth/demo";

const firebaseSchema = z.object({
  apiKey: z.string().min(1),
  authDomain: z.string().min(1),
  projectId: z.string().min(1),
  storageBucket: z.string().min(1),
  messagingSenderId: z.string().min(1),
  appId: z.string().min(1),
});

const schema = z.object({ apiUrl: z.url(), firebase: firebaseSchema });
// Demo mode never calls Firebase, so its config may be left empty.
const demoSchema = z.object({ apiUrl: z.url(), firebase: firebaseSchema.partial() });

export type PublicEnv = z.infer<typeof schema>;

let cached: PublicEnv | undefined;

/**
 * The public config, checked once on first use. Next inlines NEXT_PUBLIC_* values only
 * when each is read by its full literal name, so they are listed one by one.
 * Read lazily so pages that don't touch the API or Firebase build without a .env.local.
 */
export function publicEnv(): PublicEnv {
  if (cached) return cached;
  const result = (isDemoMode() ? demoSchema : schema).safeParse({
    apiUrl: process.env.NEXT_PUBLIC_API_URL,
    firebase: {
      apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
      authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
      projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
      storageBucket: process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET,
      messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
      appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
    },
  });
  if (!result.success) {
    const missing = result.error.issues.map((issue) => issue.path.join(".")).join(", ");
    throw new Error(`Missing or invalid frontend config (${missing}). Copy .env.example to .env.local and fill it in.`);
  }
  cached = result.data as PublicEnv;
  return cached;
}
