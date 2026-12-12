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

export const usageActionSchema = z.enum(["chat", "study", "upload"]);
export type UsageAction = z.infer<typeof usageActionSchema>;

const allowanceSchema = z.object({ used: z.number().int(), limit: z.number().int() });

/** `GET /me/usage`: today's allowances (per UTC day), how much of each is used, and when they reset. */
export const usageSchema = z.object({
  tier: z.enum(["free", "premium"]),
  resetsAt: z.string(),
  allowances: z.record(usageActionSchema, allowanceSchema),
});
export type Usage = z.infer<typeof usageSchema>;
