"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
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
import { useCreateCourse } from "@/hooks/use-courses";
import { describeError } from "@/lib/api/errors";
import { courseInputSchema, type CourseInput } from "@/lib/api/schemas";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setCreateCourseOpen } from "@/lib/store/ui-slice";

/** One dialog for the whole app, opened through Redux from the dashboard or the ⌘K palette. */
export function CreateCourseDialog() {
  const open = useAppSelector((state) => state.ui.createCourseOpen);
  const dispatch = useAppDispatch();
  const router = useRouter();
  const create = useCreateCourse();

  const form = useForm<CourseInput>({
    resolver: zodResolver(courseInputSchema),
    defaultValues: { title: "", description: "" },
  });

  function onOpenChange(next: boolean) {
    dispatch(setCreateCourseOpen(next));
    if (!next) {
      form.reset();
      create.reset();
    }
  }

  const onSubmit = form.handleSubmit((values) =>
    create.mutate(values, {
      onSuccess: (course) => {
        onOpenChange(false);
        toast.success(`Created "${course.title}"`);
        router.push(`/courses/${course.id}`); // straight in: adding documents is the next thing to do
      },
    }),
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <form noValidate onSubmit={onSubmit} className="flex flex-col gap-6">
          <DialogHeader>
            <DialogTitle>New course</DialogTitle>
            <DialogDescription>One course per subject. You&apos;ll add its PDFs next.</DialogDescription>
          </DialogHeader>

          <CourseFields form={form} idPrefix="course" />

          {create.isError && (
            <p role="alert" className="text-sm text-destructive">
              {describeError(create.error).description}
            </p>
          )}

          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="outline">
                Cancel
              </Button>
            </DialogClose>
            <Button type="submit" disabled={create.isPending} aria-busy={create.isPending}>
              {create.isPending && <Spinner aria-hidden />}
              Create course
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
