"use client";

import { Files, Loader2, MessageSquareOff } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";

import { ErrorState } from "@/components/app/error-state";
import { Composer } from "@/components/chat/composer";
import { AssistantMessage, UserMessage } from "@/components/chat/messages";
import { Starters } from "@/components/chat/starters";
import { CourseMonogram } from "@/components/courses/course-card";
import { Dropzone } from "@/components/documents/dropzone";
import { useAddFiles, useCourseUploads } from "@/components/documents/sources-panel";
import { Button } from "@/components/ui/button";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Skeleton } from "@/components/ui/skeleton";
import { stopStream, useConversation, useSendMessage } from "@/hooks/use-chat";
import { useDocuments } from "@/hooks/use-documents";
import { isInProgress } from "@/lib/api/courses";
import { ApiError } from "@/lib/api/http";
import type { Course } from "@/lib/api/schemas";
import { plural } from "@/lib/format";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { streamCleared } from "@/lib/store/chat-slice";

/** How close to the bottom (px) still counts as "following along" for auto-scroll. */
const FOLLOW_THRESHOLD = 120;

/**
 * The centre column: one conversation (?c=<id>) or a new one, and the question box.
 * Saved messages come from the API; the answer being written comes from Redux until it's saved.
 */
export function ChatView({ course }: { course: Course }) {
  const conversationId = useSearchParams().get("c");
  const conversation = useConversation(conversationId);
  const documents = useDocuments(course.id);
  const stream = useAppSelector((state) => state.chat.stream);
  const dispatch = useAppDispatch();
  const router = useRouter();
  const send = useSendMessage();

  const messages = conversation.data?.messages ?? [];
  const streamHere =
    stream.status !== "idle" &&
    stream.courseId === course.id &&
    (stream.conversationId === conversationId || stream.done?.conversationId === conversationId);
  const saved = stream.status === "done" && messages.length >= stream.baseCount + 2;
  const showStreamTurn = streamHere && !saved;
  const streaming = stream.status === "streaming";

  const ready = documents.data?.filter((document) => document.processingStatus === "completed") ?? [];
  const firstReady = ready.at(-1); // the list is newest first; suggest the earliest

  // A new conversation gets its id from the stream: put it in the URL, so a reload keeps it.
  useEffect(() => {
    if (stream.status === "done" && stream.done && streamHere && conversationId === null) {
      router.replace(`/courses/${course.id}?c=${stream.done.conversationId}`);
    }
  }, [stream.status, stream.done, streamHere, conversationId, course.id, router]);

  // Once the saved exchange has loaded, it replaces the streamed one.
  useEffect(() => {
    if (streamHere && saved) dispatch(streamCleared());
  }, [streamHere, saved, dispatch]);

  // Follow the answer as it's written, unless the reader has scrolled up to read something else.
  const scroller = useRef<HTMLDivElement>(null);
  const following = useRef(true);
  useEffect(() => {
    const element = scroller.current;
    if (element && following.current) element.scrollTop = element.scrollHeight;
  }, [stream.answer, messages.length, showStreamTurn]);

  function ask(question: string) {
    following.current = true;
    void send({ question, courseId: course.id, conversationId, baseCount: messages.length });
  }

  const hasThread = messages.length > 0 || showStreamTurn;
  const canAsk = ready.length > 0 || messages.length > 0;

  return (
    <>
      <div
        ref={scroller}
        onScroll={(event) => {
          const element = event.currentTarget;
          following.current = element.scrollHeight - element.scrollTop - element.clientHeight < FOLLOW_THRESHOLD;
        }}
        className="min-h-0 flex-1 overflow-y-auto"
      >
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-8">
          {/* A just-finished new chat stays on screen while its saved copy loads, instead of flashing a skeleton. */}
          {conversationId && conversation.isPending && !showStreamTurn ? (
            <ThreadSkeleton />
          ) : conversationId && conversation.isError ? (
            <ConversationError error={conversation.error} courseId={course.id} retry={() => conversation.refetch()} />
          ) : hasThread ? (
            <div className="flex animate-in flex-col gap-8 duration-200 fade-in">
              {messages.map((message) =>
                message.role === "user" ? (
                  <UserMessage key={message.id} content={message.content} />
                ) : (
                  <AssistantMessage
                    key={message.id}
                    content={message.content}
                    sources={message.sources}
                    invalidCitations={message.invalidCitations}
                    abstained={message.abstained}
                  />
                ),
              )}
              {/* Only the turn being asked slides in; its saved copy takes over in place, without a second entrance. */}
              {showStreamTurn && (
                <div className="flex animate-in flex-col gap-8 duration-200 fade-in slide-in-from-bottom-2">
                  <UserMessage content={stream.question} />
                  <AssistantMessage
                    content={stream.answer}
                    sources={stream.sources}
                    invalidCitations={stream.done?.invalidCitations ?? []}
                    abstained={stream.done?.abstained ?? false}
                    abstainReason={stream.done?.abstainReason}
                    status={stream.status === "idle" ? "done" : stream.status}
                    error={stream.error}
                  />
                </div>
              )}
            </div>
          ) : (
            <Welcome course={course} readyCount={ready.length} firstReady={firstReady?.fileName} onPick={ask} />
          )}
        </div>
      </div>

      <div className="mx-auto w-full max-w-3xl px-6 pb-4">
        <Composer
          onSend={ask}
          onStop={stopStream}
          streaming={streaming}
          disabled={!canAsk}
          placeholder={canAsk ? `Ask about ${course.title}…` : "Add a PDF to start asking questions"}
        />
      </div>

      {/* Screen readers hear when an answer finishes, not every word of it. */}
      <div aria-live="polite" className="sr-only">
        {streamHere && stream.status === "done" && "Answer ready."}
        {streamHere && stream.status === "stopped" && "Answer stopped."}
        {streamHere && stream.status === "error" && stream.error}
      </div>
    </>
  );
}

function ThreadSkeleton() {
  return (
    <div aria-busy aria-label="Loading conversation" className="flex flex-col gap-8">
      <Skeleton className="ml-auto h-10 w-2/3 rounded-2xl" />
      <div className="flex flex-col gap-2">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-11/12" />
        <Skeleton className="h-4 w-3/4" />
      </div>
    </div>
  );
}

function ConversationError({ error, courseId, retry }: { error: unknown; courseId: string; retry: () => void }) {
  const router = useRouter();
  if (error instanceof ApiError && error.status === 404) {
    return (
      <Empty className="border">
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <MessageSquareOff />
          </EmptyMedia>
          <EmptyTitle>Conversation not found</EmptyTitle>
          <EmptyDescription>It may have been deleted, or the link is wrong.</EmptyDescription>
        </EmptyHeader>
        <EmptyContent>
          <Button onClick={() => router.push(`/courses/${courseId}`)}>Start a new chat</Button>
        </EmptyContent>
      </Empty>
    );
  }
  return <ErrorState error={error} title="Couldn't load this conversation" onRetry={retry} />;
}

/** A new conversation: what to do next depends on the course's documents. */
function Welcome({
  course,
  readyCount,
  firstReady,
  onPick,
}: {
  course: Course;
  readyCount: number;
  firstReady: string | undefined;
  onPick: (question: string) => void;
}) {
  const documents = useDocuments(course.id);
  const uploads = useCourseUploads(course.id);
  const addFiles = useAddFiles(course.id);

  if (!documents.data) return null; // the rail shows loading and errors

  const heading = (
    <div className="flex items-start gap-4">
      <CourseMonogram title={course.title} className="size-12 text-lg" />
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight">{course.title}</h1>
        {course.description && <p className="mt-1 text-muted-foreground">{course.description}</p>}
      </div>
    </div>
  );

  if (documents.data.length === 0 && uploads.length === 0) {
    return (
      <>
        {heading}
        <div className="flex flex-col gap-4">
          <div>
            <h2 className="text-lg font-medium">Add your course PDFs</h2>
            <p className="text-sm text-muted-foreground">
              Lecture notes, chapters, handouts. Answers come only from what you add, with the page they came from.
            </p>
          </div>
          <Dropzone onFiles={addFiles} size="lg" />
        </div>
      </>
    );
  }

  if (readyCount > 0 && firstReady) {
    return (
      <>
        {heading}
        <div className="flex flex-col gap-3">
          <p className="text-muted-foreground">
            Ask anything about your {plural(readyCount, "ready document")}. Every answer cites its page.
          </p>
          <Starters documentName={firstReady} onPick={onPick} quizHref={`/courses/${course.id}?tool=quiz`} />
        </div>
      </>
    );
  }

  const working = uploads.some((upload) => upload.status !== "failed") || documents.data.some(isInProgress);
  return (
    <>
      {heading}
      <Empty className="border border-dashed py-16">
        <EmptyHeader>
          <EmptyMedia
            variant="icon"
            className={working ? "size-12 bg-primary/10 text-primary [&_svg]:size-6!" : undefined}
          >
            {working ? <Loader2 className="animate-spin" /> : <Files />}
          </EmptyMedia>
          <EmptyTitle>{working ? "Getting your PDFs ready" : "No documents are ready"}</EmptyTitle>
          <EmptyDescription>
            {working
              ? "Studora is reading and indexing them. You can ask questions as soon as one is ready."
              : "Check the reasons in Sources. Scanned PDFs without a text layer can't be read yet."}
          </EmptyDescription>
        </EmptyHeader>
      </Empty>
    </>
  );
}
