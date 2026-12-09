/** Every query key in one place, so invalidation can't drift from the queries it targets. */
export const queryKeys = {
  me: ["me"] as const,
};
