"use client";

import { ChevronRight, CircleAlert, FileUp, SearchX, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";

import { CourseMonogram } from "@/components/courses/course-card";
import { DeleteCourseDialog } from "@/components/courses/delete-course-dialog";
import { Button } from "@/components/ui/button";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Skeleton } from "@/components/ui/skeleton";
import { useCourse, useCourseCounts } from "@/hooks/use-courses";
import { ApiError } from "@/lib/api/http";

export function CourseWorkspace() {
  const { courseId } = useParams<{ courseId: string }>();
  const course = useCourse(courseId);
  const counts = useCourseCounts()?.get(courseId);
  const router = useRouter();
  const [confirmOpen, setConfirmOpen] = useState(false);

  if (course.isPending) {
    return (
      <div aria-busy className="flex flex-col gap-4">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-10 w-72" />
        <Skeleton className="h-5 w-96" />
      </div>
    );
  }

  if (course.isError) {
    const notFound = course.error instanceof ApiError && course.error.status === 404;
    return (
      <Empty className="border">
        <EmptyHeader>
          <EmptyMedia variant="icon" className={notFound ? undefined : "bg-destructive/10 text-destructive"}>
            {notFound ? <SearchX /> : <CircleAlert />}
          </EmptyMedia>
          <EmptyTitle>{notFound ? "Course not found" : "Couldn't load this course"}</EmptyTitle>
          <EmptyDescription>
            {notFound ? "It may have been deleted, or the link is wrong." : course.error.message}
          </EmptyDescription>
        </EmptyHeader>
        <EmptyContent className="flex-row justify-center">
          {!notFound && (
            <Button variant="outline" onClick={() => course.refetch()}>
              Try again
            </Button>
          )}
          <Button asChild variant={notFound ? "default" : "ghost"}>
            <Link href="/dashboard">Back to courses</Link>
          </Button>
        </EmptyContent>
      </Empty>
    );
  }

  const { data } = course;
  return (
    <div className="flex flex-col gap-8">
      <title>{`${data.title} · Studora`}</title>

      <div className="flex flex-col gap-4">
        <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-sm text-muted-foreground">
          <Link href="/dashboard" className="hover:text-foreground">
            Courses
          </Link>
          <ChevronRight className="size-3.5" aria-hidden />
          <span aria-current="page" className="truncate text-foreground">
            {data.title}
          </span>
        </nav>

        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex min-w-0 items-start gap-4">
            <CourseMonogram title={data.title} className="size-12 text-lg" />
            <div className="min-w-0">
              <h1 className="truncate text-2xl font-semibold tracking-tight">{data.title}</h1>
              {data.description && <p className="mt-1 max-w-2xl text-muted-foreground">{data.description}</p>}
            </div>
          </div>
          <Button variant="ghost" className="text-muted-foreground" onClick={() => setConfirmOpen(true)}>
            <Trash2 />
            Delete
          </Button>
        </div>
      </div>

      <Empty className="border border-dashed py-16">
        <EmptyHeader>
          <EmptyMedia variant="icon" className="size-12 bg-primary/10 text-primary [&_svg]:size-6!">
            <FileUp />
          </EmptyMedia>
          <EmptyTitle>Add your course PDFs</EmptyTitle>
          <EmptyDescription>Uploading and chat arrive in the next steps.</EmptyDescription>
        </EmptyHeader>
      </Empty>

      <DeleteCourseDialog
        course={data}
        counts={counts}
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        onDeleted={() => router.replace("/dashboard")}
      />
    </div>
  );
}
