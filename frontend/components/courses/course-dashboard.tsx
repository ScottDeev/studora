"use client";

import { CircleAlert, LibraryBig, Plus } from "lucide-react";

import { CourseCard, CourseCardSkeleton } from "@/components/courses/course-card";
import { Button } from "@/components/ui/button";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { useCourseCounts, useCourses } from "@/hooks/use-courses";
import { useNow } from "@/hooks/use-now";
import { plural } from "@/lib/format";
import { useAppDispatch } from "@/lib/store";
import { setCreateCourseOpen } from "@/lib/store/ui-slice";

const GRID = "grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4";

export function CourseDashboard() {
  const courses = useCourses();
  const counts = useCourseCounts();
  const now = useNow();
  const dispatch = useAppDispatch();
  const openCreate = () => dispatch(setCreateCourseOpen(true));

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-2xl font-semibold tracking-tight">Your courses</h1>
          <p className="text-muted-foreground">
            {courses.data?.length
              ? plural(courses.data.length, "course")
              : "Everything you study, one course at a time."}
          </p>
        </div>
        {!!courses.data?.length && (
          <Button onClick={openCreate}>
            <Plus />
            New course
          </Button>
        )}
      </div>

      {courses.isPending && (
        <ul aria-busy aria-label="Loading courses" className={GRID}>
          {Array.from({ length: 4 }, (_, index) => (
            <CourseCardSkeleton key={index} />
          ))}
        </ul>
      )}

      {courses.isError && (
        <Empty className="border">
          <EmptyHeader>
            <EmptyMedia variant="icon" className="bg-destructive/10 text-destructive">
              <CircleAlert />
            </EmptyMedia>
            <EmptyTitle>Couldn&apos;t load your courses</EmptyTitle>
            <EmptyDescription>{courses.error.message}</EmptyDescription>
          </EmptyHeader>
          <EmptyContent>
            <Button variant="outline" onClick={() => courses.refetch()}>
              Try again
            </Button>
          </EmptyContent>
        </Empty>
      )}

      {courses.isSuccess && courses.data.length === 0 && (
        <Empty className="border border-dashed py-16">
          <EmptyHeader>
            <EmptyMedia variant="icon" className="size-12 bg-primary/10 text-primary [&_svg]:size-6!">
              <LibraryBig />
            </EmptyMedia>
            <EmptyTitle>Create your first course</EmptyTitle>
            <EmptyDescription>
              A course holds the PDFs for one subject. Ask questions and every answer cites the page it came from.
            </EmptyDescription>
          </EmptyHeader>
          <EmptyContent>
            <Button onClick={openCreate}>
              <Plus />
              New course
            </Button>
          </EmptyContent>
        </Empty>
      )}

      {courses.isSuccess && courses.data.length > 0 && (
        <ul className={GRID}>
          {courses.data.map((course) => (
            <CourseCard
              key={course.id}
              course={course}
              counts={counts?.get(course.id) ?? zeroIfLoaded(counts)}
              now={now}
            />
          ))}
        </ul>
      )}
    </div>
  );
}

/** Once counts have loaded, a course missing from them simply has none. */
function zeroIfLoaded(counts: ReturnType<typeof useCourseCounts>) {
  return counts ? { documents: 0, conversations: 0 } : undefined;
}
