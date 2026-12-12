"use client";

import { Star } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { useSubmitFeedback } from "@/hooks/use-feedback";
import {
  COMMENT_LIMIT,
  PREMIUM_INTEREST,
  SATISFACTION,
  type FeedbackInput,
  type PremiumInterest,
  type Satisfaction,
} from "@/lib/api/feedback";
import { cn } from "@/lib/utils";

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  source: FeedbackInput["source"];
};

/** The feedback form (PRD §8): an overall rating, satisfaction with answers, premium interest and a comment. */
export function FeedbackDialog({ open, onOpenChange, source }: Props) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Share feedback</DialogTitle>
          <DialogDescription>Four quick questions. Only the comment is optional.</DialogDescription>
        </DialogHeader>
        {/* Mounted only while open, so every opening starts with an empty form. */}
        {open && <FeedbackForm source={source} onDone={() => onOpenChange(false)} />}
      </DialogContent>
    </Dialog>
  );
}

function FeedbackForm({ source, onDone }: { source: FeedbackInput["source"]; onDone: () => void }) {
  const [rating, setRating] = useState<number>();
  const [satisfaction, setSatisfaction] = useState<Satisfaction>();
  const [premiumInterest, setPremiumInterest] = useState<PremiumInterest>();
  const [comment, setComment] = useState("");
  const submit = useSubmitFeedback();
  const commentId = useId();
  const complete = rating !== undefined && satisfaction !== undefined && premiumInterest !== undefined;

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!complete) return;
    submit.mutate(
      { rating, satisfaction, premiumInterest, comment: comment.trim() ? comment : undefined, source },
      {
        onSuccess: () => {
          toast.success("Thanks for the feedback.");
          onDone();
        },
      },
    );
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-5">
      <Question legend="Overall, how would you rate Studora?">
        <div className="flex gap-1">
          {[1, 2, 3, 4, 5].map((value) => (
            <label
              key={value}
              className="cursor-pointer rounded-md p-1 has-focus-visible:ring-2 has-focus-visible:ring-ring"
            >
              <input
                type="radio"
                name="rating"
                value={value}
                checked={rating === value}
                onChange={() => setRating(value)}
                className="sr-only"
              />
              <Star
                aria-hidden
                className={cn(
                  "size-7 transition-colors",
                  rating !== undefined && value <= rating ? "fill-amber-400 text-amber-500" : "text-muted-foreground",
                )}
              />
              <span className="sr-only">
                {value} {value === 1 ? "star" : "stars"}
              </span>
            </label>
          ))}
        </div>
      </Question>

      <Question legend="How satisfied are you with the answers?">
        <Choices name="satisfaction" options={SATISFACTION} value={satisfaction} onChange={setSatisfaction} />
      </Question>

      <Question legend="Would you be interested in premium: a stronger model and higher daily limits?">
        <Choices
          name="premiumInterest"
          options={PREMIUM_INTEREST}
          value={premiumInterest}
          onChange={setPremiumInterest}
        />
      </Question>

      <div className="flex flex-col gap-2">
        <label htmlFor={commentId} className="text-sm font-medium">
          Anything else? <span className="font-normal text-muted-foreground">(optional)</span>
        </label>
        <Textarea
          id={commentId}
          value={comment}
          onChange={(event) => setComment(event.target.value)}
          maxLength={COMMENT_LIMIT}
          rows={3}
          placeholder="What works, what doesn't, what you'd like next"
        />
        {comment.length > COMMENT_LIMIT - 100 && (
          <p className="text-right text-xs text-muted-foreground tabular-nums">
            {comment.length} / {COMMENT_LIMIT}
          </p>
        )}
      </div>

      {submit.isError && (
        <p role="alert" className="text-sm text-destructive">
          Couldn&apos;t send your feedback. Try again.
        </p>
      )}

      <DialogFooter>
        <Button type="button" variant="ghost" onClick={onDone}>
          Cancel
        </Button>
        <Button type="submit" disabled={!complete || submit.isPending}>
          {submit.isPending ? "Sending…" : "Send feedback"}
        </Button>
      </DialogFooter>
    </form>
  );
}

function Question({ legend, children }: { legend: string; children: ReactNode }) {
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-2 text-sm font-medium">{legend}</legend>
      {children}
    </fieldset>
  );
}

/** A row of radio buttons that look like toggle chips; still plain radios for keyboards and screen readers. */
function Choices<T extends string>({
  name,
  options,
  value,
  onChange,
}: {
  name: string;
  options: readonly (readonly [T, string])[];
  value: T | undefined;
  onChange: (value: T) => void;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {options.map(([option, label]) => (
        <label
          key={option}
          className={cn(
            "cursor-pointer rounded-full border px-3 py-1.5 text-sm transition-colors has-focus-visible:ring-2 has-focus-visible:ring-ring",
            value === option ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted",
          )}
        >
          <input
            type="radio"
            name={name}
            value={option}
            checked={value === option}
            onChange={() => onChange(option)}
            className="sr-only"
          />
          {label}
        </label>
      ))}
    </div>
  );
}
