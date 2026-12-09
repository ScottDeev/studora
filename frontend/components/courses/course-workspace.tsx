"use client";

import { ChevronRight, Files, Loader2, MessagesSquare, MoreHorizontal, SearchX, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

import { ErrorState } from "@/components/app/error-state";
import { CourseMonogram } from "@/components/courses/course-card";
import { DeleteCourseDialog } from "@/components/courses/delete-course-dialog";
import { Dropzone } from "@/components/documents/dropzone";
import { SourcesPanel, useAddFiles, useCourseUploads } from "@/components/documents/sources-panel";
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
import { ApiError } from "@/lib/api/http";
import type { Course } from "@/lib/api/schemas";
import { plural } from "@/lib/format";

/** Centre-column width: comfortable reading length for answers. */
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

/** Three panes, as planned: sources on the left, the conversation in the centre, a source viewer on the right (F5). */
function Workspace({ course }: { course: Course }) {
  const documents = useDocuments(course.id);
  const uploads = useCourseUploads(course.id);
  useProcessingToasts(documents.data);
  const sourceCount = (documents.data?.length ?? 0) + uploads.length;

  return (
    // Fills the screen under the 56px header; each pane scrolls on its own.
    <div className="flex h-[calc(100dvh-3.5rem)]">
      <title>{`${course.title} · Studora`}</title>

      <aside aria-label="Sources" className="hidden w-80 shrink-0 flex-col border-r bg-sidebar lg:flex">
        <SourcesPanel courseId={course.id} />
      </aside>

      <section className="min-w-0 flex-1 overflow-y-auto">
        <Centre>
          <CourseHeader course={course} sourceCount={sourceCount} />
          <CentreState courseId={course.id} />
        </Centre>
      </section>
    </div>
  );
}

function CourseHeader({ course, sourceCount }: { course: Course; sourceCount: number }) {
  const router = useRouter();
  const counts = useCourseCounts()?.get(course.id);
  const [confirmOpen, setConfirmOpen] = useState(false);

  return (
    <div className="flex flex-col gap-4">
      <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-sm text-muted-foreground">
        <Link href="/dashboard" className="hover:text-foreground">
          Courses
        </Link>
        <ChevronRight className="size-3.5" aria-hidden />
        <span aria-current="page" className="truncate text-foreground">
          {course.title}
        </span>
      </nav>

      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 items-start gap-4">
          <CourseMonogram title={course.title} className="size-12 text-lg" />
          <div className="min-w-0">
            <h1 className="truncate text-2xl font-semibold tracking-tight">{course.title}</h1>
            {course.description && <p className="mt-1 text-muted-foreground">{course.description}</p>}
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1">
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

/** What the centre shows until chat arrives: a big drop zone, progress, or "ready". */
function CentreState({ courseId }: { courseId: string }) {
  const documents = useDocuments(courseId);
  const uploads = useCourseUploads(courseId);
  const addFiles = useAddFiles(courseId);

  if (!documents.data) return null; // the rail shows loading and errors

  const ready = documents.data.filter((document) => document.processingStatus === "completed").length;
  const working =
    uploads.some((upload) => upload.status !== "failed") ||
    documents.data.some(
      (document) => document.processingStatus === "pending" || document.processingStatus === "processing",
    );

  if (documents.data.length === 0 && uploads.length === 0) {
    return (
      <div className="flex flex-col gap-4">
        <div>
          <h2 className="text-lg font-medium">Add your course PDFs</h2>
          <p className="text-sm text-muted-foreground">
            Lecture notes, chapters, handouts. Answers come only from what you add, with the page they came from.
          </p>
        </div>
        <Dropzone onFiles={addFiles} size="lg" />
      </div>
    );
  }

  if (ready === 0 && working) {
    return (
      <Empty className="border border-dashed py-16">
        <EmptyHeader>
          <EmptyMedia variant="icon" className="size-12 bg-primary/10 text-primary [&_svg]:size-6!">
            <Loader2 className="animate-spin" />
          </EmptyMedia>
          <EmptyTitle>Getting your PDFs ready</EmptyTitle>
          <EmptyDescription>
            Studora is reading and indexing them. You can ask questions as soon as one is ready.
          </EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  }

  if (ready === 0) {
    return (
      <Empty className="border border-dashed py-16">
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <Files />
          </EmptyMedia>
          <EmptyTitle>No documents are ready</EmptyTitle>
          <EmptyDescription>
            Check the reasons in Sources. Scanned PDFs without a text layer can&apos;t be read yet.
          </EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  }

  return (
    <Empty className="border border-dashed py-16">
      <EmptyHeader>
        <EmptyMedia variant="icon" className="size-12 bg-primary/10 text-primary [&_svg]:size-6!">
          <MessagesSquare />
        </EmptyMedia>
        <EmptyTitle>{plural(ready, "document")} ready</EmptyTitle>
        <EmptyDescription>Chat with your materials arrives in the next step.</EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}
