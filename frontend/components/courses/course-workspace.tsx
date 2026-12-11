"use client";

import { ChevronRight, Files, MoreHorizontal, SearchX, SquarePen, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { ErrorState } from "@/components/app/error-state";
import { ChatView } from "@/components/chat/chat-view";
import { SourceViewer } from "@/components/chat/source-viewer";
import { DeleteCourseDialog } from "@/components/courses/delete-course-dialog";
import { SourcesPanel, useCourseUploads } from "@/components/documents/sources-panel";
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

/** Three panes: sources on the left, the conversation in the centre, the cited passage on the right. */
function Workspace({ course }: { course: Course }) {
  const documents = useDocuments(course.id);
  const uploads = useCourseUploads(course.id);
  useProcessingToasts(documents.data);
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

      <aside aria-label="Sources" className="hidden w-80 shrink-0 flex-col border-r bg-sidebar lg:flex">
        <SourcesPanel courseId={course.id} />
      </aside>

      <section aria-label="Conversation" className="flex min-w-0 flex-1 flex-col">
        <TopBar course={course} sourceCount={(documents.data?.length ?? 0) + uploads.length} />
        <ChatView course={course} />
      </section>

      {focused && wide && (
        <aside aria-label="Cited passage" className="flex w-96 shrink-0 flex-col border-l bg-sidebar">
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

function TopBar({ course, sourceCount }: { course: Course; sourceCount: number }) {
  const router = useRouter();
  const dispatch = useAppDispatch();
  const inConversation = useSearchParams().has("c");
  const streaming = useAppSelector((state) => state.chat.stream.status === "streaming");
  const counts = useCourseCounts()?.get(course.id);
  const [confirmOpen, setConfirmOpen] = useState(false);

  function newChat() {
    dispatch(streamCleared());
    router.push(`/courses/${course.id}`);
  }

  return (
    <div className="flex h-12 shrink-0 items-center justify-between gap-3 border-b px-4">
      <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1 text-sm text-muted-foreground">
        <Link href="/dashboard" className="shrink-0 hover:text-foreground">
          Courses
        </Link>
        <ChevronRight className="size-3.5 shrink-0" aria-hidden />
        <span aria-current="page" className="truncate font-medium text-foreground">
          {course.title}
        </span>
      </nav>

      <div className="flex shrink-0 items-center gap-1">
        {inConversation && (
          <Button variant="ghost" size="sm" onClick={newChat} disabled={streaming}>
            <SquarePen />
            New chat
          </Button>
        )}

        {/* Below lg the sources rail is hidden; it opens as a sheet instead. */}
        <Sheet>
          <SheetTrigger asChild>
            <Button variant="outline" size="sm" className="lg:hidden">
              <Files />
              Sources{sourceCount > 0 && <span className="text-muted-foreground tabular-nums">{sourceCount}</span>}
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-80 gap-0 p-0">
            <SheetTitle className="sr-only">Sources</SheetTitle>
            <SourcesPanel courseId={course.id} />
          </SheetContent>
        </Sheet>

        <DropdownMenu modal={false}>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" className="text-muted-foreground" aria-label="Course actions">
              <MoreHorizontal />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem variant="destructive" onSelect={() => setConfirmOpen(true)}>
              <Trash2 />
              Delete course
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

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
