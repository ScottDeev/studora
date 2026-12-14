"use client";

import { FileText, MessagesSquare, MoreHorizontal, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { DeleteCourseDialog } from "@/components/courses/delete-course-dialog";
import { EditCourseDialog } from "@/components/courses/edit-course-dialog";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import type { CourseCounts } from "@/lib/api/courses";
import type { Course } from "@/lib/api/schemas";
import { plural, timeAgo } from "@/lib/format";
import { cn } from "@/lib/utils";

export function CourseMonogram({ title, className }: { title: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "grid size-10 shrink-0 place-items-center rounded-lg bg-primary/10 text-base font-semibold text-primary",
        className,
      )}
    >
      {title.trim()[0]?.toUpperCase() ?? "?"}
    </span>
  );
}

export function CourseCard({
  course,
  counts,
  now,
}: {
  course: Course;
  counts: CourseCounts | undefined;
  now: number | null;
}) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);

  return (
    <li className="relative">
      <Link
        href={`/courses/${course.id}`}
        className="flex h-full flex-col rounded-xl border bg-card p-5 transition-[border-color,box-shadow] outline-none hover:border-primary/40 hover:shadow-sm focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <div className="flex items-start gap-3 pr-8">
          <CourseMonogram title={course.title} />
          <div className="min-w-0">
            <h2 className="truncate font-medium">{course.title}</h2>
            <p className="text-xs text-muted-foreground">
              {now === null ? " " : `Updated ${timeAgo(course.updatedAt, now)}`}
            </p>
          </div>
        </div>

        <p className="mt-4 line-clamp-2 min-h-10 text-sm text-muted-foreground">
          {course.description || <span className="italic">No description</span>}
        </p>

        <div className="mt-auto flex items-center gap-4 pt-5 text-xs text-muted-foreground">
          {counts ? (
            <>
              <span className="inline-flex items-center gap-1.5">
                <FileText className="size-3.5" aria-hidden />
                {plural(counts.documents, "document")}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <MessagesSquare className="size-3.5" aria-hidden />
                {plural(counts.conversations, "chat")}
              </span>
              {counts.processing > 0 && (
                <span className="ml-auto inline-flex items-center gap-1.5 text-primary">
                  <span aria-hidden className="size-1.5 animate-pulse rounded-full bg-primary" />
                  Processing
                </span>
              )}
            </>
          ) : (
            <Skeleton className="h-4 w-40" />
          )}
        </div>
      </Link>

      {/* Outside the link: a button inside an <a> is invalid and breaks keyboard focus. */}
      <DropdownMenu modal={false}>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="icon-sm"
            className="absolute top-4 right-4 text-muted-foreground"
            aria-label={`Actions for ${course.title}`}
          >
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

      <EditCourseDialog course={course} open={editOpen} onOpenChange={setEditOpen} />
      <DeleteCourseDialog course={course} counts={counts} open={confirmOpen} onOpenChange={setConfirmOpen} />
    </li>
  );
}

export function CourseCardSkeleton() {
  return (
    <li className="flex flex-col rounded-xl border bg-card p-5">
      <div className="flex items-start gap-3">
        <Skeleton className="size-10 rounded-lg" />
        <div className="flex flex-col gap-2">
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-3 w-24" />
        </div>
      </div>
      <Skeleton className="mt-4 h-4 w-full" />
      <Skeleton className="mt-2 h-4 w-2/3" />
      <Skeleton className="mt-6 h-4 w-40" />
    </li>
  );
}
