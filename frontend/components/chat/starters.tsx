"use client";

import { ListChecks, ScrollText, Sparkles } from "lucide-react";
import Link from "next/link";

/** Two ways into a chat, built from a real document's name so they always have something to answer from. */
export function starterQuestions(documentName: string): { icon: typeof Sparkles; text: string }[] {
  const name = documentName.replace(/\.pdf$/i, "");
  return [
    { icon: ScrollText, text: `Summarise the main ideas in ${name}` },
    { icon: Sparkles, text: `What are the key terms in ${name}, and what do they mean?` },
  ];
}

const CARD =
  "flex h-full w-full flex-col gap-2 rounded-xl border bg-card p-3 text-left text-sm transition-colors outline-none hover:border-primary/40 hover:bg-primary/[0.03] focus-visible:ring-3 focus-visible:ring-ring/50";

/** The starters, and a way into the quiz: chat answers questions; testing yourself is the quiz's job. */
export function Starters({
  documentName,
  onPick,
  quizHref,
}: {
  documentName: string;
  onPick: (question: string) => void;
  quizHref: string;
}) {
  return (
    <ul className="grid gap-2 sm:grid-cols-3">
      {starterQuestions(documentName).map(({ icon: Icon, text }) => (
        <li key={text}>
          <button type="button" onClick={() => onPick(text)} className={CARD}>
            <Icon className="size-4 text-primary" aria-hidden />
            {text}
          </button>
        </li>
      ))}
      <li>
        <Link href={quizHref} className={CARD}>
          <ListChecks className="size-4 text-primary" aria-hidden />
          Test yourself with a quiz on this course
        </Link>
      </li>
    </ul>
  );
}
