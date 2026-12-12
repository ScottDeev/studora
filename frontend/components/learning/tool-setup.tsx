"use client";

import { useMutation } from "@tanstack/react-query";
import { Loader2, X, type LucideIcon } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { CourseMonogram } from "@/components/courses/course-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useDocuments } from "@/hooks/use-documents";
import { remaining, resetTime, useRefreshUsage, useUsage } from "@/hooks/use-usage";
import { describeError } from "@/lib/api/errors";
import { ApiError } from "@/lib/api/http";
import type { Course, OutlineSettings } from "@/lib/api/schemas";
import { cn } from "@/lib/utils";

/** What a learning tool is made from: the whole course or a topic in it, and for most tools how many items. */
export type ToolSettings = OutlineSettings & { count?: number };

/**
 * What to say when a set couldn't be made. The API's own wording for 4xx; plain words otherwise.
 * `what` names it as it reads in "Couldn't write ___ this time": "good enough questions", "a good enough outline".
 */
export function toolErrorMessage(error: unknown, what: string): string {
  if (error instanceof ApiError && error.status === 502) {
    return `Couldn't write ${what} this time. Try again, or pick a topic.`;
  }
  return describeError(error).description;
}

export function isTyping(target: EventTarget | null) {
  const element = target as HTMLElement | null;
  return !!element && (element.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(element.tagName));
}

/**
 * Ask the API for a set (quiz, deck) that can be cancelled. Cancelling aborts the request; the server
 * may still finish, but its result is simply not shown.
 */
export function useCancellableGeneration<T, S extends ToolSettings>(
  request: (settings: S, signal: AbortSignal) => Promise<T>,
  onDone: (result: T, settings: S) => void,
) {
  const controller = useRef<AbortController | null>(null);
  const refreshUsage = useRefreshUsage();
  const mutation = useMutation({
    mutationFn: (settings: S) => {
      controller.current = new AbortController();
      return request(settings, controller.current.signal);
    },
    onSuccess: onDone,
    onSettled: refreshUsage, // a study set was counted, or given back if it failed
  });
  function cancel() {
    controller.current?.abort();
    mutation.reset();
  }
  return { mutation, cancel };
}

/** The form every learning tool starts with: an optional topic, and how many items when the tool has a size. */
export function ToolSetup<S extends ToolSettings>({
  course,
  title,
  intro,
  noun,
  counts,
  initial,
  startLabel,
  startIcon: StartIcon,
  needsDocument,
  onStart,
  error,
}: {
  course: Course;
  title: string;
  intro: string;
  /** Plural: "questions", "cards". */
  noun: string;
  /** The sizes to choose from; leave out for a tool without one (an outline). */
  counts?: readonly number[];
  initial: S;
  startLabel: string;
  startIcon: LucideIcon;
  needsDocument: string;
  onStart: (settings: S) => void;
  error: string | null;
}) {
  const documents = useDocuments(course.id);
  const [topic, setTopic] = useState(initial.topic ?? "");
  const [count, setCount] = useState(initial.count);
  const topicId = useId();
  const ready = documents.data?.some((document) => document.processingStatus === "completed") ?? false;
  const usage = useUsage();
  const left = remaining(usage.data, "study");
  const usedUp = left === 0;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready || usedUp) return;
    onStart({ ...initial, topic: topic.trim() || null, ...(counts ? { count } : {}) });
  }

  return (
    <div className="flex animate-in flex-col gap-8 duration-200 fade-in">
      <div className="flex items-start gap-4">
        <CourseMonogram title={course.title} className="size-12 text-lg" />
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-1 text-muted-foreground">{intro}</p>
        </div>
      </div>

      <form onSubmit={submit} className="flex flex-col gap-6 rounded-xl border bg-card p-5">
        <div className="flex flex-col gap-2">
          <label htmlFor={topicId} className="text-sm font-medium">
            Topic <span className="font-normal text-muted-foreground">(optional)</span>
          </label>
          <Input
            id={topicId}
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
            maxLength={200}
            placeholder="e.g. cellular respiration"
            aria-describedby={`${topicId}-hint`}
          />
          <p id={`${topicId}-hint`} className="text-xs text-muted-foreground">
            Leave it empty for {noun} from across the whole course.
          </p>
        </div>

        {counts && (
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 text-sm font-medium">Number of {noun}</legend>
            <div className="flex gap-2">
              {counts.map((option) => (
                <label
                  key={option}
                  className={cn(
                    "flex h-9 min-w-12 cursor-pointer items-center justify-center rounded-lg border px-3 text-sm tabular-nums transition-colors has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
                    count === option ? "border-primary bg-primary/10 font-medium text-foreground" : "hover:bg-accent",
                  )}
                >
                  <input
                    type="radio"
                    name="count"
                    value={option}
                    checked={count === option}
                    onChange={() => setCount(option)}
                    className="sr-only"
                  />
                  {option}
                </label>
              ))}
            </div>
          </fieldset>
        )}

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={!ready || usedUp}>
            <StartIcon />
            {startLabel}
          </Button>
          {documents.isSuccess && !ready && <p className="text-sm text-muted-foreground">{needsDocument}</p>}
          {ready && usage.data && left !== null && (
            <p className={cn("text-sm", usedUp ? "text-foreground" : "text-muted-foreground")}>
              {usedUp
                ? `You've used today's ${usage.data.allowances.study.limit} study sets. More at ${resetTime(usage.data)}.`
                : `${left} of ${usage.data.allowances.study.limit} study sets left today.`}
            </p>
          )}
        </div>
      </form>
    </div>
  );
}

/** While a set is being written: what, how long it usually takes, and a way out. */
export function Generating({
  noun,
  settings,
  onCancel,
}: {
  /** Plural after a count ("questions"), or the whole thing when there's none ("an outline"). */
  noun: string;
  settings: ToolSettings | undefined;
  onCancel: () => void;
}) {
  const what = settings?.topic ? `on “${settings.topic}”` : "from across your course";
  // The start button has just gone; focus the message, so a screen reader says what's happening.
  const message = useRef<HTMLParagraphElement>(null);
  useEffect(() => message.current?.focus(), []);
  return (
    <div
      aria-busy
      className="flex animate-in flex-col items-center gap-4 rounded-xl border border-dashed px-6 py-16 text-center duration-200 fade-in"
    >
      <Loader2 className="size-6 animate-spin text-primary" aria-hidden />
      <div className="flex flex-col gap-1">
        <p ref={message} tabIndex={-1} className="font-medium outline-none">
          Writing {settings?.count ? `${settings.count} ` : ""}
          {noun} {what}…
        </p>
        <p className="text-sm text-muted-foreground">This usually takes 10–30 seconds.</p>
      </div>
      <Button variant="ghost" size="sm" onClick={onCancel}>
        <X />
        Cancel
      </Button>
    </div>
  );
}
