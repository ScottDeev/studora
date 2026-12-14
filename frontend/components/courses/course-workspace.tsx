"use client";

import {
  ChevronRight,
  Layers,
  ListChecks,
  ListTree,
  MessageSquare,
  MoreHorizontal,
  PanelLeft,
  Pencil,
  SearchX,
  SquarePen,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { ErrorState } from "@/components/app/error-state";
import { ChatView } from "@/components/chat/chat-view";
import { FlashcardsView } from "@/components/flashcards/flashcards-view";
import { OutlineView } from "@/components/outline/outline-view";
import { QuizView } from "@/components/quiz/quiz-view";
import { SourceViewer } from "@/components/chat/source-viewer";
import { CourseRail } from "@/components/courses/course-rail";
import { DeleteCourseDialog } from "@/components/courses/delete-course-dialog";
import { EditCourseDialog } from "@/components/courses/edit-course-dialog";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { useCourse, useCourseCounts } from "@/hooks/use-courses";
import { useDocuments, useProcessingToasts } from "@/hooks/use-documents";
import { useMediaQuery } from "@/hooks/use-media-query";
import { ApiError } from "@/lib/api/http";
import type { Course } from "@/lib/api/schemas";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { sourceClosed, streamCleared } from "@/lib/store/chat-slice";
import { cn } from "@/lib/utils";

function Centre({ children }: { children: ReactNode }) {
  return <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-8">{children}</div>;
}

export function CourseWorkspace() {
  const { courseId } = useParams<{ courseId: string }>();
  const course = useCourse(courseId);

  if (course.isPending) {
    return (
      <Centre>
        <div aria-busy className="flex flex-col gap-4">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-10 w-72" />
          <Skeleton className="h-5 w-96" />
        </div>
      </Centre>
    );
  }

  if (course.isError) {
    return (
      <Centre>
        {course.error instanceof ApiError && course.error.status === 404 ? (
          <Empty className="border">
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <SearchX />
              </EmptyMedia>
              <EmptyTitle>Course not found</EmptyTitle>
              <EmptyDescription>It may have been deleted, or the link is wrong.</EmptyDescription>
            </EmptyHeader>
            <EmptyContent>
              <Button asChild>
                <Link href="/dashboard">Back to courses</Link>
              </Button>
            </EmptyContent>
          </Empty>
        ) : (
          <ErrorState
            error={course.error}
            title="Couldn't load this course"
            onRetry={() => course.refetch()}
            retrying={course.isFetching}
          >
            <Button asChild variant="ghost">
              <Link href="/dashboard">Back to courses</Link>
            </Button>
          </ErrorState>
        )}
      </Centre>
    );
  }

  return <Workspace course={course.data} />;
}

/** Three panes: chats and sources on the left, the conversation in the centre, the cited passage on the right. */
function Workspace({ course }: { course: Course }) {
  const documents = useDocuments(course.id);
  useProcessingToasts(documents.data);
  const tool = toolFrom(useSearchParams());
  const focused = useAppSelector((state) => state.chat.focusedSource);
  const dispatch = useAppDispatch();
  // Docked only when there's room for three columns; otherwise the passage opens as a sheet.
  const wide = useMediaQuery("(min-width: 1280px)");

  useEffect(() => {
    dispatch(sourceClosed()); // a passage from another course shouldn't follow you here
  }, [course.id, dispatch]);

  return (
    // Fills the screen under the 56px header; each pane scrolls on its own.
    <div className="flex h-[calc(100dvh-3.5rem)]">
      <title>{`${course.title} · Studora`}</title>

      <aside aria-label="Chats and sources" className="hidden w-80 shrink-0 flex-col border-r bg-sidebar lg:flex">
        <CourseRail courseId={course.id} />
      </aside>

      <section aria-label={TOOL_LABELS[tool]} className="flex min-w-0 flex-1 flex-col">
        <TopBar course={course} tool={tool} />
        {tool === "quiz" ? (
          <QuizView course={course} />
        ) : tool === "flashcards" ? (
          <FlashcardsView course={course} />
        ) : tool === "outline" ? (
          <OutlineView course={course} />
        ) : (
          <ChatView course={course} />
        )}
      </section>

      {focused && wide && (
        <aside
          aria-label="Cited passage"
          className="flex w-96 shrink-0 animate-in flex-col border-l bg-sidebar duration-200 fade-in slide-in-from-right-4"
        >
          <SourceViewer source={focused} onClose={() => dispatch(sourceClosed())} />
        </aside>
      )}
      <Sheet open={!!focused && !wide} onOpenChange={(open) => !open && dispatch(sourceClosed())}>
        <SheetContent side="right" className="w-full gap-0 p-0 sm:max-w-md" showCloseButton={false}>
          <SheetTitle className="sr-only">Cited passage</SheetTitle>
          {focused && <SourceViewer source={focused} onClose={() => dispatch(sourceClosed())} />}
        </SheetContent>
      </Sheet>
    </div>
  );
}

const STUDY_TOOLS = ["outline", "quiz", "flashcards"] as const;
export type Tool = "chat" | (typeof STUDY_TOOLS)[number];

/** Which study tool the centre shows: ?tool=outline, quiz or flashcards, otherwise chat. */
export function toolFrom(params: URLSearchParams): Tool {
  const tool = params.get("tool");
  return STUDY_TOOLS.find((study) => study === tool) ?? "chat";
}

const TOOLS: { id: Tool; label: string; icon: typeof MessageSquare }[] = [
  { id: "chat", label: "Chat", icon: MessageSquare },
  { id: "outline", label: "Outline", icon: ListTree },
  { id: "quiz", label: "Quiz", icon: ListChecks },
  { id: "flashcards", label: "Cards", icon: Layers },
];

const TOOL_LABELS: Record<Tool, string> = {
  chat: "Conversation",
  outline: "Outline",
  quiz: "Quiz",
  flashcards: "Flashcards",
};

function ToolSwitch({ courseId, tool }: { courseId: string; tool: Tool }) {
  return (
    <nav aria-label="Study tools" className="flex shrink-0 items-center gap-0.5 rounded-lg bg-muted p-0.5">
      {TOOLS.map(({ id, label, icon: Icon }) => (
        <Link
          key={id}
          href={id === "chat" ? `/courses/${courseId}` : `/courses/${courseId}?tool=${id}`}
          aria-current={tool === id ? "page" : undefined}
          className={cn(
            "flex h-7 items-center gap-1.5 rounded-md px-2.5 text-sm text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring [&_svg]:size-3.5",
            tool === id && "bg-background font-medium text-foreground shadow-sm",
          )}
        >
          <Icon aria-hidden />
          {/* Four labels don't fit beside the menu on a phone: there, only the current tool keeps its word. */}
          <span className={cn(tool !== id && "max-sm:sr-only")}>{label}</span>
        </Link>
      ))}
    </nav>
  );
}

function TopBar({ course, tool }: { course: Course; tool: Tool }) {
  const router = useRouter();
  const dispatch = useAppDispatch();
  const conversationId = useSearchParams().get("c");
  const streaming = useAppSelector((state) => state.chat.stream.status === "streaming");
  const counts = useCourseCounts()?.get(course.id);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [railOpen, setRailOpen] = useState(false);

  // Picking a chat in the mobile rail opens it: the sheet has done its job. (Adjusting state during
  // render, React's documented pattern for "reset when a value changes", rather than an effect.)
  const [openedFor, setOpenedFor] = useState(conversationId);
  if (openedFor !== conversationId) {
    setOpenedFor(conversationId);
    setRailOpen(false);
  }

  function newChat() {
    dispatch(streamCleared());
    router.push(`/courses/${course.id}`);
    document.getElementById("question")?.focus(); // straight on to the next question
  }

  return (
    <div className="flex h-12 shrink-0 items-center justify-between gap-3 border-b px-4">
      <div className="flex min-w-0 items-center gap-3">
        <nav
          aria-label="Breadcrumb"
          className="flex min-w-0 items-center gap-1 text-sm text-muted-foreground max-md:hidden"
        >
          <Link href="/dashboard" className="shrink-0 hover:text-foreground">
            Courses
          </Link>
          <ChevronRight className="size-3.5 shrink-0" aria-hidden />
          <span aria-current="page" className="truncate font-medium text-foreground">
            {course.title}
          </span>
        </nav>
        <ToolSwitch courseId={course.id} tool={tool} />
      </div>

      <div className="flex shrink-0 items-center gap-1">
        {tool === "chat" && conversationId && (
          <Button variant="ghost" size="sm" onClick={newChat} disabled={streaming}>
            <SquarePen />
            <span className="max-sm:sr-only">New chat</span>
          </Button>
        )}

        {/* Below lg the rail is hidden; it opens as a sheet instead. */}
        <Sheet open={railOpen} onOpenChange={setRailOpen}>
          <SheetTrigger asChild>
            <Button variant="outline" size="sm" className="lg:hidden">
              <PanelLeft />
              <span className="max-sm:sr-only">Chats &amp; sources</span>
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-[min(20rem,85vw)] gap-0 p-0">
            <SheetTitle className="sr-only">Chats and sources</SheetTitle>
            <CourseRail courseId={course.id} />
          </SheetContent>
        </Sheet>

        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" className="text-muted-foreground" aria-label="Course actions">
              <MoreHorizontal />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => setEditOpen(true)}>
              <Pencil />
              Edit course
            </DropdownMenuItem>
            <DropdownMenuItem variant="destructive" onSelect={() => setConfirmOpen(true)}>
              <Trash2 />
              Delete course
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      <EditCourseDialog course={course} open={editOpen} onOpenChange={setEditOpen} />
      <DeleteCourseDialog
        course={course}
        counts={counts}
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        onDeleted={() => router.replace("/dashboard")}
      />
    </div>
  );
}
