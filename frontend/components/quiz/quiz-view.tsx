"use client";

import { CircleCheck, CircleX, ListChecks, RotateCw, SlidersHorizontal } from "lucide-react";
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

/** The centre column in quiz mode: set one up, take it a question at a time, then see how it went. */
export function QuizView({ course }: { course: Course }) {
  const dispatch = useAppDispatch();
  const attempt = useAppSelector((state) => state.quiz.attempts[course.id]);
  const lastSettings = useAppSelector((state) => state.quiz.settings[course.id]) ?? DEFAULT_SETTINGS;
  const { mutation: generate, cancel } = useCancellableGeneration(
    (settings: QuizSettings, signal) => learningToolsApi.quiz(course.id, settings, signal),
    (quiz, settings) => dispatch(quizStarted({ courseId: course.id, quiz, settings })),
  );
  const error = generate.isError ? toolErrorMessage(generate.error, "good enough questions") : null;

  let content;
  if (generate.isPending) {
    content = <Generating noun="questions" settings={generate.variables} onCancel={cancel} />;
  } else if (!attempt) {
    content = (
      <ToolSetup
        course={course}
        title="Quiz yourself"
        intro={`Multiple-choice questions from ${course.title}. Every answer shows the page it came from.`}
        noun="questions"
        counts={COUNTS}
        initial={lastSettings}
        startLabel="Start quiz"
        startIcon={ListChecks}
        needsDocument="A quiz needs at least one ready document. Add a PDF in Sources."
        onStart={(settings) => generate.mutate(settings)}
        error={error}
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
        error={error}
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
