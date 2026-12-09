"use client";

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
import { useDeleteCourse } from "@/hooks/use-courses";
import type { CourseCounts } from "@/lib/api/courses";
import type { Course } from "@/lib/api/schemas";
import { plural } from "@/lib/format";

/** Spells out what goes with the course, so nobody loses a semester of notes by accident. */
export function deleteSummary(counts: CourseCounts | undefined): string {
  if (!counts) return "This deletes the course with all its documents and conversations.";
  const parts = [plural(counts.documents, "document"), plural(counts.conversations, "conversation")];
  return `This deletes the course, its ${parts.join(" and ")}.`;
}

export function DeleteCourseDialog({
  course,
  counts,
  open,
  onOpenChange,
  onDeleted,
}: {
  course: Course;
  counts: CourseCounts | undefined;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Called as the delete starts (it's optimistic): e.g. leave the course page. */
  onDeleted?: () => void;
}) {
  const remove = useDeleteCourse();

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete &ldquo;{course.title}&rdquo;?</AlertDialogTitle>
          <AlertDialogDescription>{deleteSummary(counts)} You can&apos;t undo this.</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            onClick={() => {
              remove.mutate(course);
              onDeleted?.();
            }}
          >
            Delete course
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
