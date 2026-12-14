"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { toast } from "sonner";

import { CourseFields } from "@/components/courses/course-fields";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Spinner } from "@/components/ui/spinner";
import { useUpdateCourse } from "@/hooks/use-courses";
import { describeError } from "@/lib/api/errors";
import { courseInputSchema, type Course, type CourseInput } from "@/lib/api/schemas";

/** Rename a course or change its description. Mounted only while open, so it always starts from the saved values. */
export function EditCourseDialog({
  course,
  open,
  onOpenChange,
}: {
  course: Course;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        {open && <EditCourseForm course={course} onDone={() => onOpenChange(false)} />}
      </DialogContent>
    </Dialog>
  );
}

function EditCourseForm({ course, onDone }: { course: Course; onDone: () => void }) {
  const update = useUpdateCourse();
  const form = useForm<CourseInput>({
    resolver: zodResolver(courseInputSchema),
    defaultValues: { title: course.title, description: course.description },
  });

  const onSubmit = form.handleSubmit((values) => {
    if (values.title === course.title && values.description === course.description) return onDone();
    update.mutate(
      { id: course.id, input: values },
      {
        onSuccess: (saved) => {
          onDone();
          toast.success(saved.title === course.title ? "Course updated" : `Renamed to "${saved.title}"`);
        },
      },
    );
  });

  return (
    <form noValidate onSubmit={onSubmit} className="flex flex-col gap-6">
      <DialogHeader>
        <DialogTitle>Edit course</DialogTitle>
        <DialogDescription>Change the title or description. Documents and chats stay as they are.</DialogDescription>
      </DialogHeader>

      <CourseFields form={form} idPrefix="edit-course" />

      {update.isError && (
        <p role="alert" className="text-sm text-destructive">
          {describeError(update.error).description}
        </p>
      )}

      <DialogFooter>
        <DialogClose asChild>
          <Button type="button" variant="outline">
            Cancel
          </Button>
        </DialogClose>
        <Button type="submit" disabled={update.isPending} aria-busy={update.isPending}>
          {update.isPending && <Spinner aria-hidden />}
          Save changes
        </Button>
      </DialogFooter>
    </form>
  );
}
