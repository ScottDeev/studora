import type { z } from "zod";

/** Any failed API call. `detail` is the API's own message when it sent one, safe to show the user. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(detail);
    this.name = "ApiError";
  }
}

export const UNREACHABLE = "Can't connect to Studora. Check your internet connection and try again.";

type Method = "GET" | "POST" | "PATCH" | "DELETE";

export type RequestOptions<T> = {
  method?: Method;
  /** A FormData body is sent as-is (uploads); anything else is sent as JSON. */
  body?: unknown;
  /** Checks the response shape, so a backend change fails loudly here instead of deep in a component. */
  schema?: z.ZodType<T>;
  signal?: AbortSignal;
};

export type ApiClientOptions = {
  baseUrl: () => string;
  /** The bearer token, or null when signed out. `forceRefresh` asks for a new one instead of the cached one. */
  getToken: (forceRefresh: boolean) => Promise<string | null>;
  /** Called when the API still says 401 after a fresh token: the session is over. */
  onUnauthorized: () => void | Promise<void>;
  fetch?: typeof fetch;
};

/** FastAPI errors are `{detail: string}` or, for validation, `{detail: [{msg}]}`. */
export async function readDetail(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    const detail = (body as { detail?: unknown } | null)?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && typeof detail[0]?.msg === "string") return detail[0].msg;
  } catch {
    // not JSON: fall through
  }
  return `Request failed (${response.status}).`;
}

export function createApiClient(options: ApiClientOptions) {
  const fetchImpl = options.fetch ?? ((...args: Parameters<typeof fetch>) => globalThis.fetch(...args));

  async function send(path: string, method: Method, body: unknown, signal: AbortSignal | undefined, force: boolean) {
    const headers = new Headers();
    const token = await options.getToken(force);
    if (token) headers.set("Authorization", `Bearer ${token}`);

    let payload: BodyInit | undefined;
    if (body instanceof FormData) {
      payload = body;
    } else if (body !== undefined) {
      headers.set("Content-Type", "application/json");
      payload = JSON.stringify(body);
    }

    try {
      return await fetchImpl(`${options.baseUrl()}${path}`, { method, headers, body: payload, signal });
    } catch (error) {
      if (signal?.aborted) throw error; // let TanStack Query see the abort as an abort
      throw new ApiError(0, UNREACHABLE);
    }
  }

  async function request<T>(path: string, { method = "GET", body, schema, signal }: RequestOptions<T> = {}) {
    let response = await send(path, method, body, signal, false);
    if (response.status === 401) {
      // The cached token may have expired a moment ago: retry once with a fresh one.
      response = await send(path, method, body, signal, true);
      if (response.status === 401) await options.onUnauthorized();
    }
    if (!response.ok) throw new ApiError(response.status, await readDetail(response));
    if (response.status === 204) return undefined as T;

    const data: unknown = await response.json();
    return schema ? schema.parse(data) : (data as T);
  }

  return {
    request,
    get: <T>(path: string, schema?: z.ZodType<T>, signal?: AbortSignal) => request(path, { schema, signal }),
    post: <T>(path: string, body?: unknown, schema?: z.ZodType<T>, signal?: AbortSignal) =>
      request(path, { method: "POST", body, schema, signal }),
    patch: <T>(path: string, body: unknown, schema?: z.ZodType<T>) => request(path, { method: "PATCH", body, schema }),
    delete: (path: string) => request<void>(path, { method: "DELETE" }),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
