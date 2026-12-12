"use client";

import { Layers, RotateCw, SlidersHorizontal } from "lucide-react";
import { useEffect, useRef } from "react";

import { SourceList } from "@/components/chat/messages";
import {
  Generating,
  isTyping,
  ToolSetup,
  toolErrorMessage,
  useCancellableGeneration,
} from "@/components/learning/tool-setup";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { learningToolsApi } from "@/lib/api/learning-tools";
import type { Course, QuizSettings } from "@/lib/api/schemas";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import {
  cardFlipped,
  cardMarked,
  deckEnded,
  deckStarted,
  reviewStarted,
  roundResult,
  type DeckSession,
} from "@/lib/store/flashcards-slice";
import { cn } from "@/lib/utils";

const COUNTS = [5, 10, 20] as const;
const DEFAULT_SETTINGS: QuizSettings = { topic: null, count: 10 };

/** The centre column in flashcards mode: set up a deck, go through it, then review what's still being learned. */
export function FlashcardsView({ course }: { course: Course }) {
  const dispatch = useAppDispatch();
  const session = useAppSelector((state) => state.flashcards.sessions[course.id]);
  const lastSettings = useAppSelector((state) => state.flashcards.settings[course.id]) ?? DEFAULT_SETTINGS;
  const { mutation: generate, cancel } = useCancellableGeneration(
    (settings: QuizSettings, signal) => learningToolsApi.flashcards(course.id, settings, signal),
    (deck, settings) => dispatch(deckStarted({ courseId: course.id, deck, settings })),
  );
  const error = generate.isError ? toolErrorMessage(generate.error, "good enough cards") : null;

  let content;
  if (generate.isPending) {
    content = <Generating noun="cards" settings={generate.variables} onCancel={cancel} />;
  } else if (!session) {
    content = (
      <ToolSetup
        course={course}
        title="Flashcards"
        intro={`Cards to recall from ${course.title}. Mark what you knew, then review the rest until it sticks.`}
        noun="cards"
        counts={COUNTS}
        initial={lastSettings}
        startLabel="Make flashcards"
        startIcon={Layers}
        needsDocument="Flashcards need at least one ready document. Add a PDF in Sources."
        onStart={(settings) => generate.mutate(settings)}
        error={error}
      />
    );
  } else if (session.position >= session.round.length) {
    content = (
      <RoundSummary
        courseId={course.id}
        session={session}
        onAgain={() => generate.mutate(lastSettings)}
        onChange={() => {
          generate.reset();
          dispatch(deckEnded({ courseId: course.id }));
        }}
        error={error}
      />
    );
  } else {
    content = <CardStudy courseId={course.id} session={session} />;
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-8">{content}</div>
    </div>
  );
}

function CardStudy({ courseId, session }: { courseId: string; session: DeckSession }) {
  const dispatch = useAppDispatch();
  const card = session.cards[session.round[session.position]];
  const { flipped, position } = session;
  const front = useRef<HTMLDivElement>(null);
  const back = useRef<HTMLDivElement>(null);

  // Focus follows the card: its front when it arrives, its answer once flipped, so a screen reader reads it.
  useEffect(() => {
    (flipped ? back : front).current?.focus();
  }, [flipped, position]);

  // Space shows the answer; then 1 is "still learning" and 2 is "knew it".
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (event.metaKey || event.ctrlKey || event.altKey || isTyping(target)) return;
      if (!flipped && event.key === " " && target?.tagName !== "BUTTON") {
        event.preventDefault();
        dispatch(cardFlipped({ courseId }));
      } else if (flipped && (event.key === "1" || event.key === "2")) {
        event.preventDefault();
        dispatch(cardMarked({ courseId, mark: event.key === "1" ? "learning" : "knew" }));
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [courseId, dispatch, flipped]);

  const face =
    "flex min-h-64 flex-col gap-4 rounded-2xl border bg-card p-6 shadow-sm outline-none backface-hidden [grid-area:1/1] focus-visible:ring-3 focus-visible:ring-ring/50";

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between gap-3 text-sm text-muted-foreground">
          <span className="tabular-nums">
            {session.roundNumber > 1 && <span>Review · </span>}
            Card {position + 1} of {session.round.length}
            {session.topic && <span> · {session.topic}</span>}
          </span>
          <Button variant="ghost" size="sm" onClick={() => dispatch(deckEnded({ courseId }))}>
            End
          </Button>
        </div>
        <Progress value={(position / session.round.length) * 100} aria-label="Deck progress" />
      </div>

      {/* Both faces share one grid cell, so the card is as tall as its longer side; the hidden face is inert. */}
      <div key={position} className="animate-in duration-200 fade-in perspective-distant">
        <div
          className={cn("grid transition-transform duration-500 transform-3d", flipped && "rotate-y-180")}
          onClick={() => !flipped && dispatch(cardFlipped({ courseId }))}
        >
          <div ref={front} tabIndex={-1} inert={flipped} aria-hidden={flipped} className={cn(face, "cursor-pointer")}>
            <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Recall</p>
            <p className="my-auto text-xl leading-snug font-semibold tracking-tight">{card.front}</p>
          </div>
          <div ref={back} tabIndex={-1} inert={!flipped} aria-hidden={!flipped} className={cn(face, "rotate-y-180")}>
            <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Answer</p>
            <p className="text-lg leading-relaxed">{card.back}</p>
            <div className="mt-auto">
              <SourceList sources={card.sources} />
            </div>
          </div>
        </div>
      </div>

      {flipped ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => dispatch(cardMarked({ courseId, mark: "learning" }))}>
            Still learning
          </Button>
          <Button onClick={() => dispatch(cardMarked({ courseId, mark: "knew" }))}>Knew it</Button>
          <p className="text-xs text-muted-foreground max-sm:hidden">Tip: press 1 or 2.</p>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={() => dispatch(cardFlipped({ courseId }))}>Show answer</Button>
          <p className="text-xs text-muted-foreground max-sm:hidden">Say it to yourself first. Tip: press Space.</p>
        </div>
      )}
    </div>
  );
}

function RoundSummary({
  courseId,
  session,
  onAgain,
  onChange,
  error,
}: {
  courseId: string;
  session: DeckSession;
  onAgain: () => void;
  onChange: () => void;
  error: string | null;
}) {
  const dispatch = useAppDispatch();
  const { knew, learning } = roundResult(session);
  const total = session.round.length;
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);

  return (
    <div className="flex animate-in flex-col gap-8 duration-200 fade-in">
      <div className="flex flex-col gap-3">
        <h2 ref={heading} tabIndex={-1} className="text-2xl font-semibold tracking-tight outline-none">
          {session.roundNumber > 1 ? "Review done: you" : "You"} knew {knew.length} of {total}
        </h2>
        <Progress value={(knew.length / total) * 100} aria-label="Cards known" />
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          {learning.length > 0 && (
            <Button onClick={() => dispatch(reviewStarted({ courseId }))}>
              <RotateCw />
              Review the {learning.length} still learning
            </Button>
          )}
          <Button variant={learning.length > 0 ? "outline" : "default"} onClick={onAgain}>
            <Layers />
            Another deck
          </Button>
          <Button variant="outline" onClick={onChange}>
            <SlidersHorizontal />
            Change topic or size
          </Button>
        </div>
      </div>

      {learning.length > 0 ? (
        <section className="flex flex-col gap-3">
          <h3 className="text-sm font-medium text-muted-foreground">Still learning</h3>
          <ul className="flex flex-col gap-2">
            {learning.map((index) => {
              const card = session.cards[index];
              return (
                <li key={index} className="flex flex-col gap-1 rounded-xl border p-4">
                  <p className="font-medium">{card.front}</p>
                  <p className="text-sm leading-relaxed">{card.back}</p>
                  <div className="pt-1">
                    <SourceList sources={card.sources} />
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      ) : (
        <p className="text-muted-foreground">Every card in this round marked as known.</p>
      )}
    </div>
  );
}
