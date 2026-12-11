"use client";

import { Check, Copy, FileText, SearchX, Square, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { AnswerBody } from "@/components/chat/answer-body";
import { LogoMark } from "@/components/logo";
import { Button } from "@/components/ui/button";
import type { DoneEvent, Source } from "@/lib/api/schemas";
import { pageLabel, splitGeneralKnowledge } from "@/lib/chat/citations";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { sourceFocused } from "@/lib/store/chat-slice";
import { cn } from "@/lib/utils";

export function UserMessage({ content }: { content: string }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[85%] rounded-2xl rounded-br-md bg-muted px-4 py-2.5 text-[15px] leading-relaxed whitespace-pre-wrap">
        {content}
      </p>
    </div>
  );
}

const ABSTAIN_HINTS: Record<NonNullable<DoneEvent["abstainReason"]> | "unknown", string> = {
  low_relevance: "Nothing in this course's PDFs matched closely. Try rephrasing, or upload the chapter that covers it.",
  not_in_sources:
    "The closest passages didn't answer it. Try asking more specifically, or upload the chapter that covers it.",
  unknown: "Try rephrasing, or upload the chapter that covers it.",
};

/** The answer couldn't come from the student's materials: say so plainly, not as an error. */
function NotFoundNotice({ text, reason }: { text: string; reason: DoneEvent["abstainReason"] | undefined }) {
  return (
    <div className="flex gap-3 rounded-lg border border-dashed bg-muted/40 px-4 py-3">
      <SearchX className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
      <div className="flex flex-col gap-1">
        <p className="text-[15px]">{text}</p>
        <p className="text-sm text-muted-foreground">{ABSTAIN_HINTS[reason ?? "unknown"]}</p>
      </div>
    </div>
  );
}

/** The cited passages under an answer, as buttons that open the source panel. */
export function SourceList({ sources }: { sources: Source[] }) {
  const dispatch = useAppDispatch();
  const focused = useAppSelector((state) => state.chat.focusedSource);
  if (!sources.length) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {sources.map((source) => {
        const active =
          focused?.documentId === source.documentId &&
          focused.number === source.number &&
          focused.pageStart === source.pageStart;
        return (
          <button
            key={source.number}
            type="button"
            onClick={() => dispatch(sourceFocused(source))}
            aria-pressed={active}
            aria-label={`Open source ${source.number}: ${source.documentName}, ${pageLabel(source.pageStart, source.pageEnd)}`}
            className={cn(
              "inline-flex max-w-full items-center gap-2 rounded-lg border bg-card px-2.5 py-1.5 text-xs text-muted-foreground transition-colors outline-none hover:border-primary/40 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring",
              active && "border-primary/50 bg-primary/5 text-foreground",
            )}
          >
            <span className="font-mono font-medium text-primary">{source.number}</span>
            <FileText className="size-3.5 shrink-0" aria-hidden />
            <span className="truncate">{source.documentName}</span>
            <span className="shrink-0 font-mono">{pageLabel(source.pageStart, source.pageEnd)}</span>
          </button>
        );
      })}
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      variant="ghost"
      size="icon-sm"
      className="text-muted-foreground"
      aria-label={copied ? "Copied" : "Copy answer"}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        } catch {
          toast.error("Couldn't copy. Select the text and copy it instead.");
        }
      }}
    >
      {copied ? <Check /> : <Copy />}
    </Button>
  );
}

export type AssistantMessageProps = {
  content: string;
  sources: Source[];
  invalidCitations: number[];
  abstained: boolean;
  abstainReason?: DoneEvent["abstainReason"];
  status?: "streaming" | "done" | "stopped" | "error";
  error?: string | null;
};

export function AssistantMessage({
  content,
  sources,
  invalidCitations,
  abstained,
  abstainReason,
  status = "done",
  error,
}: AssistantMessageProps) {
  const streaming = status === "streaming";
  const [fromMaterials, general] = splitGeneralKnowledge(content);

  return (
    <article className="group/answer flex gap-3" aria-busy={streaming}>
      <LogoMark className="mt-0.5 size-7 rounded-lg [&_svg]:size-4" />
      <div className="flex min-w-0 flex-1 flex-col gap-3">
        {streaming && !content && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <span className="size-1.5 animate-pulse rounded-full bg-primary" aria-hidden />
            Searching your materials…
          </p>
        )}

        {abstained && fromMaterials ? (
          <>
            <NotFoundNotice text={fromMaterials} reason={abstainReason} />
            {general && (
              <AnswerBody text={general} sources={sources} invalidCitations={invalidCitations} streaming={streaming} />
            )}
          </>
        ) : (
          content && (
            <AnswerBody text={content} sources={sources} invalidCitations={invalidCitations} streaming={streaming} />
          )
        )}

        {status === "stopped" && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Square className="size-3.5 fill-current" aria-hidden />
            Stopped. This answer wasn&apos;t saved.
          </p>
        )}
        {status === "error" && (
          <p role="alert" className="flex items-center gap-2 text-sm text-destructive">
            <TriangleAlert className="size-4 shrink-0" aria-hidden />
            {error}
          </p>
        )}

        {!streaming && <SourceList sources={sources} />}

        {status === "done" && content && (
          <div className="-ml-1.5 flex opacity-0 transition-opacity group-hover/answer:opacity-100 focus-within:opacity-100 pointer-coarse:opacity-100">
            <CopyButton text={content} />
          </div>
        )}
      </div>
    </article>
  );
}
