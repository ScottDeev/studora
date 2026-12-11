"use client";

import { FileText, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { Source } from "@/lib/api/schemas";
import { pageLabel } from "@/lib/chat/citations";

/** The right-hand panel: the cited passage itself, so a claim can be checked without leaving the chat. */
export function SourceViewer({ source, onClose }: { source: Source; onClose: () => void }) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex items-center justify-between border-b px-4 py-3">
        <h2 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Source {source.number}</h2>
        <Button
          variant="ghost"
          size="icon-sm"
          className="text-muted-foreground"
          onClick={onClose}
          aria-label="Close source"
        >
          <X />
        </Button>
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
        <div className="flex items-start gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary">
            <FileText className="size-4" aria-hidden />
          </span>
          <div className="min-w-0">
            <p className="font-medium break-words">{source.documentName}</p>
            <p className="font-mono text-sm text-muted-foreground">{pageLabel(source.pageStart, source.pageEnd)}</p>
          </div>
        </div>

        {source.text ? (
          <blockquote className="rounded-lg border-l-2 border-primary bg-muted/40 px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap">
            {source.text}
          </blockquote>
        ) : (
          <p className="rounded-lg border border-dashed px-4 py-3 text-sm text-muted-foreground">
            This answer was saved before Studora kept the passage text. Open {source.documentName} at{" "}
            {pageLabel(source.pageStart, source.pageEnd)} to read it.
          </p>
        )}
      </div>
    </div>
  );
}
