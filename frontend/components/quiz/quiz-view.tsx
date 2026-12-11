"use client";

import { useMutation } from "@tanstack/react-query";
import { CircleCheck, CircleX, ListChecks, Loader2, RotateCw, SlidersHorizontal, X } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { SourceList } from "@/components/chat/messages";
import { CourseMonogram } from "@/components/courses/course-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { useDocuments } from "@/hooks/use-documents";
import { describeError } from "@/lib/api/errors";
import { ApiError } from "@/lib/api/http";
import { learningToolsApi } from "@/lib/api/learning-tools";
import type { Course, QuizSettings } from "@/lib/api/schemas";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import {
  optionChosen,
  questionAdvanced,
  quizEnded,
  quizStarted,
  score,
  type QuizAttempt,
} from "@/lib/store/quiz-slice";
import { cn } from "@/lib/utils";

const COUNTS = [3, 5, 10] as const;
const DEFAULT_SETTINGS: QuizSettings = { topic: null, count: 5 };
const LETTERS = ["A", "B", "C", "D", "E", "F"];

/** What to say when a quiz couldn't be made. The API's own wording for 4xx; plain words otherwise. */
export function quizErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === 502) {
    return "Couldn't write good enough questions this time. Try again, or pick a topic.";
  }
  return describeError(error).description;
}

function isTyping(target: EventTarget | null) {
  const element = target as HTMLElement | null;
  return !!element && (element.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(element.tagName));
}

/** The centre column in quiz mode: set one up, take it a question at a time, then see how it went. */
export function QuizView({ course }: { course: Course }) {
  const dispatch = useAppDispatch();
  const attempt = useAppSelector((state) => state.quiz.attempts[course.id]);
  const lastSettings = useAppSelector((state) => state.quiz.settings[course.id]) ?? DEFAULT_SETTINGS;
  const controller = useRef<AbortController | null>(null);

  const generate = useMutation({
    mutationFn: (settings: QuizSettings) => {
      controller.current = new AbortController();
      return learningToolsApi.quiz(course.id, settings, controller.current.signal);
    },
    onSuccess: (quiz, settings) => dispatch(quizStarted({ courseId: course.id, quiz, settings })),
  });

  function cancel() {
    controller.current?.abort(); // the server may finish anyway; its quiz is simply not shown
    generate.reset();
  }

  let content;
  if (generate.isPending) {
    content = <Generating settings={generate.variables} onCancel={cancel} />;
  } else if (!attempt) {
    content = (
      <QuizSetup
        course={course}
        initial={lastSettings}
        onStart={(settings) => generate.mutate(settings)}
        error={generate.isError ? quizErrorMessage(generate.error) : null}
      />
    );
  } else if (attempt.current >= attempt.questions.length) {
    content = (
      <QuizResults
        attempt={attempt}
        onAgain={() => generate.mutate(lastSettings)}
        onChange={() => {
          generate.reset();
          dispatch(quizEnded({ courseId: course.id }));
        }}
        error={generate.isError ? quizErrorMessage(generate.error) : null}
      />
    );
  } else {
    content = <QuestionCard courseId={course.id} attempt={attempt} />;
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-8">{content}</div>
    </div>
  );
}

function QuizSetup({
  course,
  initial,
  onStart,
  error,
}: {
  course: Course;
  initial: QuizSettings;
  onStart: (settings: QuizSettings) => void;
  error: string | null;
}) {
  const documents = useDocuments(course.id);
  const [topic, setTopic] = useState(initial.topic ?? "");
  const [count, setCount] = useState(initial.count);
  const topicId = useId();
  const ready = documents.data?.some((document) => document.processingStatus === "completed") ?? false;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready) return;
    onStart({ topic: topic.trim() || null, count });
  }

  return (
    <div className="flex animate-in flex-col gap-8 duration-200 fade-in">
      <div className="flex items-start gap-4">
        <CourseMonogram title={course.title} className="size-12 text-lg" />
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight">Quiz yourself</h1>
          <p className="mt-1 text-muted-foreground">
            Multiple-choice questions from {course.title}. Every answer shows the page it came from.
          </p>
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
            Leave it empty for questions from across the whole course.
          </p>
        </div>

        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-medium">Number of questions</legend>
          <div className="flex gap-2">
            {COUNTS.map((option) => (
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

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={!ready}>
            <ListChecks />
            Start quiz
          </Button>
          {documents.isSuccess && !ready && (
            <p className="text-sm text-muted-foreground">
              A quiz needs at least one ready document. Add a PDF in Sources.
            </p>
          )}
        </div>
      </form>
    </div>
  );
}

function Generating({ settings, onCancel }: { settings: QuizSettings | undefined; onCancel: () => void }) {
  const what = settings?.topic ? `on “${settings.topic}”` : "from across your course";
  // "Start quiz" has just gone; focus the message, so a screen reader says what's happening.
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
          Writing {settings?.count ?? ""} questions {what}…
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

function QuestionCard({ courseId, attempt }: { courseId: string; attempt: QuizAttempt }) {
  const dispatch = useAppDispatch();
  const index = attempt.current;
  const question = attempt.questions[index];
  const chosen = attempt.answers[index];
  const answered = chosen !== null;
  const correct = chosen === question.correctOption;
  const last = index === attempt.questions.length - 1;
  const heading = useRef<HTMLHeadingElement>(null);
  const next = useRef<HTMLButtonElement>(null);

  // A new question: move focus to it, so a screen reader starts there. An answer: move it to "Next".
  useEffect(() => heading.current?.focus(), [index]);
  useEffect(() => {
    if (answered) next.current?.focus();
  }, [answered]);

  // 1–4 or A–D picks an option, from anywhere on the page.
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (answered || event.metaKey || event.ctrlKey || event.altKey || isTyping(event.target)) return;
      const key = event.key.toUpperCase();
      const option = /^[1-9]$/.test(key) ? Number(key) - 1 : LETTERS.indexOf(key);
      if (option >= 0 && option < question.options.length) {
        event.preventDefault();
        dispatch(optionChosen({ courseId, option }));
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [answered, courseId, dispatch, question.options.length]);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between gap-3 text-sm text-muted-foreground">
          <span className="tabular-nums">
            Question {index + 1} of {attempt.questions.length}
            {attempt.topic && <span> · {attempt.topic}</span>}
          </span>
          <Button variant="ghost" size="sm" onClick={() => dispatch(quizEnded({ courseId }))}>
            End quiz
          </Button>
        </div>
        <Progress value={((index + (answered ? 1 : 0)) / attempt.questions.length) * 100} aria-label="Quiz progress" />
      </div>

      {/* Always present, so the verdict is announced the moment it's filled in. */}
      <p role="status" className="sr-only">
        {answered &&
          (correct
            ? `Correct. ${question.explanation}`
            : `Not quite. The answer is ${LETTERS[question.correctOption]}: ${question.options[question.correctOption]}. ${question.explanation}`)}
      </p>

      {/* Keyed by question, so each one gets its own entrance. */}
      <div key={index} className="flex animate-in flex-col gap-6 duration-200 fade-in slide-in-from-bottom-2">
        <h2 ref={heading} tabIndex={-1} className="text-xl leading-snug font-semibold tracking-tight outline-none">
          {question.question}
        </h2>

        <ul className="flex flex-col gap-2" aria-label="Options">
          {question.options.map((option, optionIndex) => {
            const isCorrect = optionIndex === question.correctOption;
            const isChosen = optionIndex === chosen;
            return (
              <li key={optionIndex}>
                <button
                  type="button"
                  disabled={answered}
                  onClick={() => dispatch(optionChosen({ courseId, option: optionIndex }))}
                  className={cn(
                    "flex w-full items-start gap-3 rounded-xl border bg-card p-3 text-left text-[15px] leading-relaxed transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                    !answered && "hover:border-primary/40 hover:bg-primary/[0.03]",
                    answered && isCorrect && "border-success/60 bg-success/10",
                    answered && isChosen && !isCorrect && "border-destructive/60 bg-destructive/10",
                    answered && !isCorrect && !isChosen && "opacity-60",
                  )}
                >
                  {/* The letter is for the eye and the keyboard shortcut; a screen reader reads the option itself. */}
                  <span
                    aria-hidden
                    className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-md border text-xs font-medium"
                  >
                    {answered && isCorrect ? (
                      <CircleCheck className="size-4 text-success" aria-hidden />
                    ) : answered && isChosen ? (
                      <CircleX className="size-4 text-destructive" aria-hidden />
                    ) : (
                      LETTERS[optionIndex]
                    )}
                  </span>
                  <span>
                    {option}
                    {answered && isCorrect && <span className="sr-only">, correct answer</span>}
                    {answered && isChosen && !isCorrect && <span className="sr-only">, your answer</span>}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>

        {answered && (
          <div className="flex animate-in flex-col gap-3 rounded-xl border bg-muted/40 p-4 duration-200 fade-in">
            <p className="flex items-center gap-2 font-medium">
              {correct ? (
                <CircleCheck className="size-4 text-success" aria-hidden />
              ) : (
                <CircleX className="size-4 text-destructive" aria-hidden />
              )}
              {correct ? "Correct" : `Not quite. The answer is ${LETTERS[question.correctOption]}.`}
            </p>
            <p className="text-[15px] leading-relaxed">{question.explanation}</p>
            <SourceList sources={question.sources} />
          </div>
        )}

        {answered ? (
          <div>
            <Button ref={next} onClick={() => dispatch(questionAdvanced({ courseId }))}>
              {last ? "See results" : "Next question"}
            </Button>
          </div>
        ) : (
          <p className="text-xs text-muted-foreground max-sm:hidden">
            Tip: press 1–{question.options.length} or A–{LETTERS[question.options.length - 1]} to answer.
          </p>
        )}
      </div>
    </div>
  );
}

function QuizResults({
  attempt,
  onAgain,
  onChange,
  error,
}: {
  attempt: QuizAttempt;
  onAgain: () => void;
  onChange: () => void;
  error: string | null;
}) {
  const right = score(attempt);
  const total = attempt.questions.length;
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);

  return (
    <div className="flex animate-in flex-col gap-8 duration-200 fade-in">
      <div className="flex flex-col gap-3">
        <h2 ref={heading} tabIndex={-1} className="text-2xl font-semibold tracking-tight outline-none">
          You got {right} of {total} right
        </h2>
        <Progress value={(right / total) * 100} aria-label="Score" />
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <Button onClick={onAgain}>
            <RotateCw />
            Another quiz
          </Button>
          <Button variant="outline" onClick={onChange}>
            <SlidersHorizontal />
            Change topic or length
          </Button>
        </div>
      </div>

      <ol className="flex flex-col gap-4" aria-label="Your answers">
        {attempt.questions.map((question, index) => {
          const chosen = attempt.answers[index];
          const isRight = chosen === question.correctOption;
          return (
            <li key={index} className="flex flex-col gap-2 rounded-xl border p-4">
              <p className="flex items-start gap-2 font-medium">
                {isRight ? (
                  <CircleCheck className="mt-0.5 size-4 shrink-0 text-success" aria-label="Right" />
                ) : (
                  <CircleX className="mt-0.5 size-4 shrink-0 text-destructive" aria-label="Wrong" />
                )}
                <span>
                  {index + 1}. {question.question}
                </span>
              </p>
              <div className="flex flex-col gap-1 pl-6 text-sm">
                {!isRight && chosen !== null && (
                  <p className="text-muted-foreground">
                    Your answer: <span className="text-foreground line-through">{question.options[chosen]}</span>
                  </p>
                )}
                <p className="text-muted-foreground">
                  Answer:{" "}
                  <span className="font-medium text-foreground">{question.options[question.correctOption]}</span>
                </p>
                <p className="leading-relaxed">{question.explanation}</p>
              </div>
              <div className="pl-6">
                <SourceList sources={question.sources} />
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
