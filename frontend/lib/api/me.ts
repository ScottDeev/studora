import { z } from "zod";

/** `GET /me`: the caller as the API sees them. The tier is set by the server, never by the client. */
export const meSchema = z.object({
  id: z.string(),
  tier: z.enum(["free", "premium"]),
});

export type Me = z.infer<typeof meSchema>;
