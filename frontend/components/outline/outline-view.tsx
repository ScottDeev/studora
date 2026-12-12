"use client";

import { ChevronRight, ListTree, RefreshCw, RotateCw, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { SourceList } from "@/components/chat/messages";
import { Generating, ToolSetup, toolErrorMessage, useCancellableGeneration } from "@/components/learning/tool-setup";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useDocuments } from "@/hooks/use-documents";
import { useNow } from "@/hooks/use-now";
import { changesSince, outlineName, useDeleteOutline, useOutlines, useRememberOutline } from "@/hooks/use-outlines";
import { describeError } from "@/lib/api/errors";
import { learningToolsApi } from "@/lib/api/learning-tools";
import type { Course, Outline, OutlineSettings } from "@/lib/api/schemas";
import { plural, timeAgo } from "@/lib/format";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { outlineShown } from "@/lib/store/outline-slice";
import { cn } from "@/lib/utils";

/**
 * The centre column in outline mode. Outlines are saved: opening the tab shows the course's outline straight
 * away, with no model call; one is only made when asked for, and making it again replaces the saved one.
 */
export function OutlineView({ course }: { course: Course }) {
  const dispatch = useAppDispatch();
  const saved = useOutlines(course.id);
  const remember = useRememberOutline(course.id);
  const choice = useAppSelector((state) => state.outline.shown[course.id]);
  const { mutation: generate, cancel } = useCancellableGeneration(
    (settings: OutlineSettings, signal) => learningToolsApi.outline(course.id, settings, signal),
    (outline) => {
      remember(outline);
      dispatch(outlineShown({ courseId: course.id, outlineId: outline.id }));
    },
  );
  const error = generate.isError ? toolErrorMessage(generate.error, "a good enough outline") : null;
  const make = (settings: OutlineSettings) => generate.mutate(settings);

  // Not chosen yet: the whole-course outline if there is one. A chosen outline that's since been deleted: the list.
  const outlines = saved.data ?? [];
  const shown =
    choice === null
      ? undefined
      : choice === undefined
        ? outlines.find((outline) => outline.topic === null)
        : outlines.find((outline) => outline.id === choice);

  let content;
  if (generate.isPending) {
    content = <Generating noun="an outline" settings={generate.variables} onCancel={cancel} />;
  } else if (saved.isPending) {
    content = <OutlineSkeleton />;
  } else if (shown) {
    content = (
      <OutlineDocument
        course={course}
        outline={shown}
        onRemake={() => make({ topic: shown.topic })}
        onShowAll={() => {
          generate.reset();
          dispatch(outlineShown({ courseId: course.id, outlineId: null }));
        }}
        error={error}
      />
    );
  } else {
    content = (
      <>
        <ToolSetup
          course={course}
          title="Outline"
          intro={`The main topics of ${course.title}, the key concepts in each, and where they come from. Outlines are saved, so you can come back to them.`}
          noun="an outline"
          initial={{ topic: null }}
          startLabel="Make an outline"
          startIcon={ListTree}
          needsDocument="An outline needs at least one ready document. Add a PDF in Sources."
          onStart={make}
          error={error}
        />
        {saved.isError ? (
          <div role="alert" className="flex flex-wrap items-center gap-3 text-sm text-destructive">
            Couldn&apos;t load your saved outlines. {describeError(saved.error).description}
            <Button variant="outline" size="sm" onClick={() => saved.refetch()}>
              <RefreshCw />
              Retry
            </Button>
          </div>
        ) : (
          <SavedOutlines
            courseId={course.id}
            outlines={outlines}
            onOpen={(outline) => dispatch(outlineShown({ courseId: course.id, outlineId: outline.id }))}
          />
        )}
      </>
    );
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-8">{content}</div>
    </div>
  );
}

/** "Your course has changed since…: 1 document added", or null when the outline is up to date. */
function useChanges(courseId: string, outline: Outline): string | null {
  const documents = useDocuments(courseId);
  const changes = changesSince(outline, documents.data);
  if (!changes) return null;
  const parts = [
    changes.added && `${plural(changes.added, "document")} added`,
    changes.removed && `${plural(changes.removed, "document")} removed`,
  ].filter(Boolean);
  return parts.join(", ");
}

function SavedOutlines({
  courseId,
  outlines,
  onOpen,
}: {
  courseId: string;
  outlines: Outline[];
  onOpen: (outline: Outline) => void;
}) {
  if (outlines.length === 0) return null;
  return (
    <section aria-labelledby="saved-outlines" className="flex flex-col gap-3">
      <h2 id="saved-outlines" className="text-sm font-medium text-muted-foreground">
        Saved outlines
      </h2>
      <ul className="flex flex-col divide-y rounded-xl border">
        {outlines.map((outline) => (
          <SavedOutlineRow key={outline.id} courseId={courseId} outline={outline} onOpen={() => onOpen(outline)} />
        ))}
      </ul>
    </section>
  );
}

function SavedOutlineRow({ courseId, outline, onOpen }: { courseId: string; outline: Outline; onOpen: () => void }) {
  const now = useNow();
  const remove = useDeleteOutline(courseId);
  const changed = useChanges(courseId, outline);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const name = outlineName(outline);

  return (
    <li className="flex items-center gap-1 pr-2">
      <button
        type="button"
        onClick={onOpen}
        className="flex min-w-0 flex-1 items-center gap-3 rounded-xl px-4 py-3 text-left outline-none hover:bg-accent/60 focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="truncate text-sm font-medium">{name}</span>
          {/* The clock only exists in the browser; the line keeps its height until then. */}
          <span className="h-4 text-xs text-muted-foreground">
            {now !== null && `Made ${timeAgo(outline.createdAt, now)}`}
            {changed && <span className="text-amber-700 dark:text-amber-400"> · Out of date</span>}
          </span>
        </span>
        <ChevronRight className="size-4 shrink-0 text-muted-foreground" aria-hidden />
      </button>
      <Button
        variant="ghost"
        size="icon-sm"
        className="shrink-0 text-muted-foreground"
        aria-label={`Delete outline: ${name}`}
        onClick={() => setConfirmOpen(true)}
      >
        <Trash2 />
      </Button>

      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this outline?</AlertDialogTitle>
            <AlertDialogDescription>
              The outline of &ldquo;{name}&rdquo; will be deleted. Your documents stay, and you can make it again later.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={() => remove.mutate(outline)}>
              Delete outline
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </li>
  );
}

function OutlineDocument({
  course,
  outline,
  onRemake,
  onShowAll,
  error,
}: {
  course: Course;
  outline: Outline;
  onRemake: () => void;
  onShowAll: () => void;
  error: string | null;
}) {
  const now = useNow();
  const changed = useChanges(course.id, outline);
  // A different outline (or a remade one) arrives: move focus to its title, so a screen reader starts there.
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), [outline.id, outline.createdAt]);

  return (
    <article className="flex animate-in flex-col gap-10 duration-200 fade-in">
      <header className="flex flex-col gap-3">
        <h1 ref={heading} tabIndex={-1} className="text-2xl font-semibold tracking-tight outline-none">
          {outline.topic ? `Outline: ${outline.topic}` : `Outline of ${course.title}`}
        </h1>
        <p className="text-sm text-muted-foreground">
          {now !== null && `Made ${timeAgo(outline.createdAt, now)}. `}
          {outline.topic
            ? "From the passages that best match this topic."
            : "From a sample of passages spread across your course: the main ideas, not every section."}
        </p>
        {changed && (
          <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-sm">
            Your course has changed since this outline was made: {changed}.
          </p>
        )}
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <Button variant={changed ? "default" : "outline"} size="sm" onClick={onRemake}>
            <RotateCw />
            {changed ? "Update outline" : "Make again"}
          </Button>
          <Button variant="outline" size="sm" onClick={onShowAll}>
            <ListTree />
            All outlines
          </Button>
        </div>
      </header>

      <ol className="flex flex-col gap-10">
        {outline.topics.map((topic, t) => (
          <li key={t} className="flex flex-col gap-5">
            <h2 className="flex items-baseline gap-3 text-xl font-semibold tracking-tight">
              <span className="font-mono text-sm text-primary tabular-nums" aria-hidden>
                {String(t + 1).padStart(2, "0")}
              </span>
              {topic.title}
            </h2>
            <ul className="flex flex-col gap-6 border-l pl-5 sm:ml-2">
              {topic.subtopics.map((subtopic, s) => (
                <li key={s} className="flex flex-col gap-3">
                  <h3 className="font-medium">{subtopic.title}</h3>
                  <dl className="flex flex-col gap-2">
                    {subtopic.concepts.map((concept, c) => (
                      <div key={c} className="text-sm leading-relaxed">
                        <dt className="inline font-medium after:content-['_—_']">{concept.term}</dt>
                        <dd className="inline text-muted-foreground">{concept.meaning}</dd>
                      </div>
                    ))}
                  </dl>
                  <SourceList sources={subtopic.sources} />
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </article>
  );
}

function OutlineSkeleton() {
  return (
    <div aria-busy aria-label="Loading outlines" className="flex flex-col gap-6">
      <Skeleton className="h-8 w-2/3" />
      <Skeleton className="h-4 w-1/2" />
      {[0, 1, 2].map((row) => (
        <div key={row} className={cn("flex flex-col gap-2", row > 0 && "pt-2")}>
          <Skeleton className="h-6 w-1/3" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
        </div>
      ))}
    </div>
  );
}
