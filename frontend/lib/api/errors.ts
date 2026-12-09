import { ApiError } from "./http";

export type ErrorKind = "offline" | "server" | "notFound" | "rateLimited" | "request" | "unknown";

export type FriendlyError = { kind: ErrorKind; title: string; description: string };

/**
 * What to tell a student when something fails. Server internals (5xx) never reach the screen;
 * 4xx details are written by our API for users, so they're shown as they are.
 */
export function describeError(error: unknown): FriendlyError {
  if (!(error instanceof ApiError)) {
    // A response that didn't match its schema, or a bug: nothing the user can act on but a retry.
    return {
      kind: "unknown",
      title: "Something went wrong",
      description: "Try again. If it keeps happening, reload the page.",
    };
  }
  if (error.status === 0) {
    return {
      kind: "offline",
      title: "Can't connect to Studora",
      description: "Check your internet connection and try again.",
    };
  }
  if (error.status >= 500) {
    return {
      kind: "server",
      title: "Studora is having trouble",
      description: "Something went wrong on our side. Try again in a moment.",
    };
  }
  if (error.status === 404) return { kind: "notFound", title: "Not found", description: error.detail };
  if (error.status === 429) {
    return { kind: "rateLimited", title: "Slow down a little", description: error.detail };
  }
  return { kind: "request", title: "That didn't work", description: error.detail };
}
