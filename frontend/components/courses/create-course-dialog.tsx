"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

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
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import { useCreateCourse } from "@/hooks/use-courses";
import { describeError } from "@/lib/api/errors";
import { courseInputSchema, type CourseInput } from "@/lib/api/schemas";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setCreateCourseOpen } from "@/lib/store/ui-slice";

const DESCRIPTION_MAX = 1000;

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
  const description = useWatch({ control: form.control, name: "description" });
  const { errors } = form.formState;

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

          <FieldGroup>
            <Field data-invalid={!!errors.title || undefined}>
              <FieldLabel htmlFor="course-title">Title</FieldLabel>
              <Input
                id="course-title"
                placeholder="Biology 101"
                autoComplete="off"
                autoFocus
                aria-invalid={!!errors.title}
                {...form.register("title")}
              />
              <FieldError errors={[errors.title]} />
            </Field>

            <Field data-invalid={!!errors.description || undefined}>
              <div className="flex items-baseline justify-between">
                <FieldLabel htmlFor="course-description">
                  Description <span className="font-normal text-muted-foreground">(optional)</span>
                </FieldLabel>
                <span className="text-xs text-muted-foreground tabular-nums">
                  {description.length}/{DESCRIPTION_MAX}
                </span>
              </div>
              <Textarea
                id="course-description"
                placeholder="Cell biology, genetics and evolution. Spring term."
                rows={3}
                aria-invalid={!!errors.description}
                {...form.register("description")}
              />
              {errors.description ? (
                <FieldError errors={[errors.description]} />
              ) : (
                <FieldDescription>Helps you tell similar courses apart.</FieldDescription>
              )}
            </Field>
          </FieldGroup>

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
