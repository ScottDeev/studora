import { publicEnv } from "@/lib/env";
import { getIdToken, signOut } from "@/lib/firebase/auth";

import { ApiError, readDetail, UNREACHABLE } from "./http";
import { documentSchema, type StudyDocument } from "./schemas";

type Sent = { status: number; body: string };

function abortError() {
  return new DOMException("Upload cancelled", "AbortError");
}

/** One XHR upload. XHR, not fetch, because only XHR reports upload progress. */
function send(
  url: string,
  form: FormData,
  token: string | null,
  onProgress: (fraction: number) => void,
  signal?: AbortSignal,
) {
  return new Promise<Sent>((resolve, reject) => {
    if (signal?.aborted) return reject(abortError());
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => resolve({ status: xhr.status, body: xhr.responseText });
    xhr.onerror = () => reject(new ApiError(0, UNREACHABLE));
    xhr.onabort = () => reject(abortError());
    signal?.addEventListener("abort", () => xhr.abort(), { once: true });
    xhr.send(form);
  });
}

export type UploadOptions = {
  courseId: string;
  file: File;
  onProgress?: (fraction: number) => void;
  signal?: AbortSignal;
};

/**
 * Upload a PDF into a course. The API answers 202 with the new document (status "pending");
 * processing happens after, and the documents list polls for it.
 * Same token rules as the fetch client: one retry with a fresh token on 401, then sign out.
 */
export async function uploadDocument({
  courseId,
  file,
  onProgress = () => {},
  signal,
}: UploadOptions): Promise<StudyDocument> {
  const url = `${publicEnv().apiUrl}/documents`;
  const form = () => {
    const data = new FormData();
    data.append("courseId", courseId);
    data.append("file", file, file.name);
    return data;
  };

  let sent = await send(url, form(), await getIdToken(false), onProgress, signal);
  if (sent.status === 401) {
    sent = await send(url, form(), await getIdToken(true), onProgress, signal);
    if (sent.status === 401) await signOut();
  }
  if (sent.status < 200 || sent.status >= 300) {
    throw new ApiError(sent.status, await readDetail(new Response(sent.body, { status: sent.status })));
  }
  return documentSchema.parse(JSON.parse(sent.body));
}
