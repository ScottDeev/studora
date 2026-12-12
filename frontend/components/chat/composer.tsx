"use client";

import { ArrowUp, Square } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";
import { useMe } from "@/hooks/use-me";
import { remaining, resetTime, useUsage } from "@/hooks/use-usage";
import { cn } from "@/lib/utils";

/** Mirrors the API's MAX_MESSAGE_CHARS (backend app/api/chat.py). */
export const MAX_MESSAGE_CHARS = 2000;

function isTyping(target: EventTarget | null) {
  const element = target as HTMLElement | null;
  return !!element && (element.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(element.tagName));
}

export function Composer({
  onSend,
  onStop,
  streaming,
  disabled = false,
  placeholder,
}: {
  onSend: (question: string) => void;
  onStop: () => void;
  streaming: boolean;
  /** No ready documents yet: typing is pointless until one is. */
  disabled?: boolean;
  placeholder: string;
}) {
  const [value, setValue] = useState("");
  const input = useRef<HTMLTextAreaElement>(null);
  const question = value.trim();
  const tooLong = value.length > MAX_MESSAGE_CHARS;
  const usage = useUsage();
  const left = remaining(usage.data, "chat");
  const canSend = !!question && !tooLong && !streaming && !disabled && left !== 0;

  // "/" jumps to the question box from anywhere on the page.
  useEffect(() => {
    function onKeyDown(event: globalThis.KeyboardEvent) {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || isTyping(event.target)) return;
      event.preventDefault();
      input.current?.focus();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, []);

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (!canSend) return;
    onSend(question);
    setValue("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends; Shift+Enter is a new line; Enter while composing (IME) is left alone.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-1.5">
      <div
        className={cn(
          "flex items-end gap-2 rounded-2xl border bg-card p-2 pl-4 shadow-sm transition-[border-color,box-shadow]",
          "focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/30",
          tooLong && "border-destructive",
        )}
      >
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <textarea
          id="question"
          ref={input}
          rows={1}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={onKeyDown}
          disabled={disabled}
          placeholder={placeholder}
          aria-invalid={tooLong || undefined}
          className="field-sizing-content max-h-48 min-h-9 flex-1 resize-none bg-transparent py-1.5 text-[15px] outline-none placeholder:text-muted-foreground disabled:cursor-not-allowed"
        />
        {streaming ? (
          <Button
            type="button"
            size="icon"
            variant="secondary"
            className="rounded-xl"
            onClick={onStop}
            aria-label="Stop answering"
          >
            <Square className="size-3.5 fill-current" />
          </Button>
        ) : (
          <Button type="submit" size="icon" className="rounded-xl" disabled={!canSend} aria-label="Send question">
            <ArrowUp />
          </Button>
        )}
      </div>
      <div className="flex justify-between px-2 text-xs text-muted-foreground">
        <ModelNote />
        {usage.data && left !== null && left <= 5 && value.length <= MAX_MESSAGE_CHARS - 200 && (
          <span className={cn("shrink-0", left === 0 && "text-foreground")}>
            {left === 0
              ? `No questions left today. More at ${resetTime(usage.data)}.`
              : `${left} ${left === 1 ? "question" : "questions"} left today`}
          </span>
        )}
        {value.length > MAX_MESSAGE_CHARS - 200 && (
          <span className={cn("tabular-nums", tooLong && "text-destructive")}>
            {value.length}/{MAX_MESSAGE_CHARS}
          </span>
        )}
      </div>
    </form>
  );
}

/** Which model answers, and for free users that it's open-weight (PRD 4.1). Until it's known, the general note. */
function ModelNote() {
  const me = useMe();
  if (!me.data) return <span>Answers come from your PDFs. Check the cited pages.</span>;
  return (
    <span>
      {me.data.tier === "free"
        ? `Free plan: answers by ${me.data.model}, an open-weight model.`
        : `Answers by ${me.data.model}.`}{" "}
      Check the cited pages.
    </span>
  );
}
