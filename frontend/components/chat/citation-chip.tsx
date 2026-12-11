"use client";

import { FileText } from "lucide-react";

import { HoverCard, HoverCardContent, HoverCardTrigger } from "@/components/ui/hover-card";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Source } from "@/lib/api/schemas";
import { pageLabel } from "@/lib/chat/citations";
import { useAppDispatch } from "@/lib/store";
import { sourceFocused } from "@/lib/store/chat-slice";
import { cn } from "@/lib/utils";

const CHIP =
  "mx-0.5 inline-grid h-[1.15rem] min-w-[1.15rem] place-items-center rounded-full px-1 align-[0.12em] font-mono text-[11px] leading-none font-medium";

/** What to say about a passage in a preview: a short opening, cut at a word. */
function preview(text: string, max = 180): string {
  const flat = text.replace(/\s+/g, " ").trim();
  if (flat.length <= max) return flat;
  return `${flat.slice(0, flat.lastIndexOf(" ", max))}…`;
}

/**
 * One citation marker. Three states, shown honestly:
 * a resolved source (hover to preview, click to open), a number the model cited that matches
 * no source (struck through), or a number still waiting for its source while the answer streams.
 */
export function CitationChip({
  number,
  source,
  invalid,
}: {
  number: number;
  source: Source | undefined;
  invalid: boolean;
}) {
  const dispatch = useAppDispatch();

  if (invalid) {
    return (
      <Tooltip>
        <TooltipTrigger asChild>
          <span
            tabIndex={0}
            aria-label={`Citation ${number} doesn't match a source`}
            className={cn(CHIP, "bg-muted text-muted-foreground line-through decoration-1")}
          >
            {number}
          </span>
        </TooltipTrigger>
        <TooltipContent>This citation doesn&apos;t match a source</TooltipContent>
      </Tooltip>
    );
  }

  if (!source) {
    return (
      <span aria-label={`Citation ${number}`} className={cn(CHIP, "bg-primary/10 text-primary/70")}>
        {number}
      </span>
    );
  }

  const label = `Source ${number}: ${source.documentName}, ${pageLabel(source.pageStart, source.pageEnd)}`;
  return (
    <HoverCard openDelay={250} closeDelay={100}>
      <HoverCardTrigger asChild>
        <button
          type="button"
          aria-label={label}
          onClick={() => dispatch(sourceFocused(source))}
          className={cn(
            CHIP,
            "bg-primary/10 text-primary transition-colors outline-none hover:bg-primary hover:text-primary-foreground focus-visible:ring-2 focus-visible:ring-ring",
          )}
        >
          {number}
        </button>
      </HoverCardTrigger>
      <HoverCardContent align="start" className="w-80">
        <div className="flex flex-col gap-2">
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <FileText className="size-3.5 shrink-0" aria-hidden />
            <span className="truncate font-medium text-foreground">{source.documentName}</span>
            <span className="ml-auto shrink-0 font-mono">{pageLabel(source.pageStart, source.pageEnd)}</span>
          </p>
          {source.text ? <p className="text-sm leading-relaxed text-muted-foreground">{preview(source.text)}</p> : null}
          <p className="text-xs text-primary">Click to open the passage</p>
        </div>
      </HoverCardContent>
    </HoverCard>
  );
}
