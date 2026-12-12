"use client";

import { MessageSquareHeart, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { FeedbackDialog } from "@/components/feedback/feedback-dialog";
import { Button } from "@/components/ui/button";
import { useFeedbackStatus, useRecordPrompt } from "@/hooks/use-feedback";

/**
 * Asks for feedback once the API says it's time (after three chats, PRD §8). A small card, not a modal:
 * it never interrupts a question. "Not now" and answering both stop it for good.
 */
export function FeedbackPrompt() {
  const status = useFeedbackStatus();
  const record = useRecordPrompt();
  const [formOpen, setFormOpen] = useState(false);
  const reported = useRef(false);
  const asking = status.data?.shouldAsk === true;

  useEffect(() => {
    if (!asking || reported.current) return;
    reported.current = true; // once per page load, not on every render
    record.mutate("shown");
  }, [asking, record]);

  return (
    <>
      {asking && !formOpen && (
        <section
          aria-labelledby="feedback-prompt-title"
          className="fixed top-16 right-4 z-40 flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-3 rounded-xl border bg-background p-4 shadow-lg motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-top-2"
        >
          <div className="flex items-start gap-3">
            <MessageSquareHeart aria-hidden className="mt-0.5 size-5 shrink-0 text-primary" />
            <div className="flex-1">
              <h2 id="feedback-prompt-title" className="text-sm font-medium">
                How is Studora working for you?
              </h2>
              <p className="mt-1 text-sm text-muted-foreground">Four quick questions help us improve it.</p>
            </div>
            <Button
              variant="ghost"
              size="icon"
              className="-mt-1 -mr-1 size-7"
              aria-label="Not now"
              onClick={() => record.mutate("dismissed")}
            >
              <X />
            </Button>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" size="sm" onClick={() => record.mutate("dismissed")}>
              Not now
            </Button>
            <Button size="sm" onClick={() => setFormOpen(true)}>
              Share feedback
            </Button>
          </div>
        </section>
      )}
      {/* Closing the form without sending brings the card back: only "Not now" or an answer ends it. */}
      <FeedbackDialog open={formOpen} onOpenChange={setFormOpen} source="prompt" />
    </>
  );
}
