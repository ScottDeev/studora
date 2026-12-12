import { z } from "zod";

/** `GET /feedback/status`: whether to ask for feedback now (after three chats, and only until answered or dismissed). */
export const feedbackStatusSchema = z.object({ shouldAsk: z.boolean() });
export type FeedbackStatus = z.infer<typeof feedbackStatusSchema>;

export const SATISFACTION = [
  ["very_dissatisfied", "Very dissatisfied"],
  ["dissatisfied", "Dissatisfied"],
  ["neutral", "Neutral"],
  ["satisfied", "Satisfied"],
  ["very_satisfied", "Very satisfied"],
] as const;
export type Satisfaction = (typeof SATISFACTION)[number][0];

export const PREMIUM_INTEREST = [
  ["yes", "Yes"],
  ["maybe", "Maybe"],
  ["no", "No"],
] as const;
export type PremiumInterest = (typeof PREMIUM_INTEREST)[number][0];

/** `POST /feedback`. The API adds who sent it, their plan and when. */
export type FeedbackInput = {
  rating: number; // 1-5
  satisfaction: Satisfaction;
  premiumInterest: PremiumInterest;
  comment?: string;
  source: "prompt" | "menu";
};

export const COMMENT_LIMIT = 1000;
