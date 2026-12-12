import { z } from "zod";

/**
 * `GET /me`: the caller as the API sees them. The tier is set by the server, never by the client;
 * model is the one that answers them, shown so free users know it's an open-weight model.
 */
export const meSchema = z.object({
  id: z.string(),
  tier: z.enum(["free", "premium"]),
  model: z.string(),
});

export type Me = z.infer<typeof meSchema>;
