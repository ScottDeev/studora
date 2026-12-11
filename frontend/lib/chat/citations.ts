/**
 * Display helpers for an answer's text. They never change what the model wrote: they only decide
 * how it's shown (citation markers as chips, the general-knowledge part highlighted).
 */

/** The same pattern as the backend (app/rag/citations.py): [2], [1, 3], 【2】, ［2］. */
const CITATION = /[[【［](\d+(?:\s*,\s*\d+)*)[\]】］]/g;

/** Fenced code (closed, or still open while streaming) and inline code: citations there stay text. */
const CODE = /```[\s\S]*?(?:```|$)|`[^`\n]*`/g;

/** The general-knowledge label the prompt asks for (backend app/rag/prompts.py). */
export const GENERAL_KNOWLEDGE_LABEL = "From general knowledge:";

function tagCitations(text: string): string {
  return text.replace(CITATION, (_match, numbers: string) =>
    numbers
      .split(",")
      .map((number) => `<cite-ref n="${Number(number)}"></cite-ref>`)
      .join(""),
  );
}

/** Turn citation markers into <cite-ref> tags for the markdown renderer, leaving code untouched. */
export function markCitations(text: string): string {
  let out = "";
  let last = 0;
  for (const match of text.matchAll(CODE)) {
    out += tagCitations(text.slice(last, match.index)) + match[0];
    last = match.index + match[0].length;
  }
  return out + tagCitations(text.slice(last));
}

/** Split at the general-knowledge label, as the backend does: [from your materials, labelled part or ""]. */
export function splitGeneralKnowledge(text: string): [string, string] {
  const start = text.toLowerCase().indexOf(GENERAL_KNOWLEDGE_LABEL.toLowerCase());
  return start === -1 ? [text, ""] : [text.slice(0, start).trimEnd(), text.slice(start)];
}

/** "p. 11" or "pp. 11–13". */
export function pageLabel(start: number, end: number): string {
  return start === end ? `p. ${start}` : `pp. ${start}–${end}`;
}
