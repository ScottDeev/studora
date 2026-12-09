/** Mirrors the API's MAX_UPLOAD_MB (backend/app/core/config.py). The API checks again and is the authority. */
export const MAX_UPLOAD_MB = 20;
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;

/** Why this file can't be uploaded, or null if it can. Catches the obvious cases before a slow upload. */
export function rejectReason(file: Pick<File, "name" | "type" | "size">): string | null {
  const looksLikePdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
  if (!looksLikePdf) return `${file.name} isn't a PDF. Only PDF files are supported.`;
  if (file.size === 0) return `${file.name} is empty.`;
  if (file.size > MAX_UPLOAD_BYTES) return `${file.name} is larger than ${MAX_UPLOAD_MB} MB.`;
  return null;
}
