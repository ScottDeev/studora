"use client";

import { ListChecks, ScrollText, Sparkles } from "lucide-react";

/** Three ways in, built from a real document's name so they always have something to answer from. */
export function starterQuestions(documentName: string): { icon: typeof Sparkles; text: string }[] {
  const name = documentName.replace(/\.pdf$/i, "");
  return [
    { icon: ScrollText, text: `Summarise the main ideas in ${name}` },
    { icon: Sparkles, text: `What are the key terms in ${name}, and what do they mean?` },
    { icon: ListChecks, text: `Quiz me with three questions on ${name}` },
  ];
}

export function Starters({ documentName, onPick }: { documentName: string; onPick: (question: string) => void }) {
  return (
    <ul className="grid gap-2 sm:grid-cols-3">
      {starterQuestions(documentName).map(({ icon: Icon, text }) => (
        <li key={text}>
          <button
            type="button"
            onClick={() => onPick(text)}
            className="flex h-full w-full flex-col gap-2 rounded-xl border bg-card p-3 text-left text-sm transition-colors outline-none hover:border-primary/40 hover:bg-primary/[0.03] focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <Icon className="size-4 text-primary" aria-hidden />
            {text}
          </button>
        </li>
      ))}
    </ul>
  );
}
