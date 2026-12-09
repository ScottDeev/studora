import { BookOpenText, Quote, Sparkles } from "lucide-react";
import Link from "next/link";

import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";

const POINTS = [
  {
    icon: BookOpenText,
    title: "Your materials",
    text: "Upload lecture PDFs into a course. Studora reads them page by page.",
  },
  { icon: Quote, title: "Cited answers", text: "Every answer points to the document and page it came from." },
  {
    icon: Sparkles,
    title: "Honest gaps",
    text: "If your materials don't cover it, Studora says so, and labels anything else.",
  },
];

export default function HomePage() {
  return (
    <div className="flex min-h-full flex-1 flex-col">
      <header className="mx-auto flex w-full max-w-[1440px] items-center justify-between px-6 py-5 lg:px-10">
        <Logo />
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Button variant="ghost" asChild>
            <Link href="/login">Sign in</Link>
          </Button>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col justify-center px-6 pb-24 lg:px-10">
        <p className="mb-4 text-sm font-medium text-primary">Study assistant</p>
        <h1 className="max-w-4xl text-4xl font-semibold tracking-tight text-balance sm:text-5xl lg:text-6xl">
          Answers from your own course materials, with the page they came from.
        </h1>
        <p className="mt-6 max-w-2xl text-lg text-pretty text-muted-foreground lg:text-xl">
          Upload your PDFs, ask questions, and check every claim against the source.
        </p>
        <div className="mt-8 flex gap-3">
          <Button size="lg" asChild>
            <Link href="/register">Get started</Link>
          </Button>
          <Button size="lg" variant="outline" asChild>
            <Link href="/login">I have an account</Link>
          </Button>
        </div>

        <ul className="mt-20 grid gap-6 sm:grid-cols-3 lg:mt-28 lg:gap-8">
          {POINTS.map(({ icon: Icon, title, text }) => (
            <li key={title} className="rounded-xl border bg-card p-5 lg:p-7">
              <Icon className="size-5 text-primary" aria-hidden />
              <h2 className="mt-3 font-medium">{title}</h2>
              <p className="mt-1 text-sm text-muted-foreground">{text}</p>
            </li>
          ))}
        </ul>
      </main>
    </div>
  );
}
