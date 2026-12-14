"use client";

import { useWatch, type UseFormReturn } from "react-hook-form";

import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { CourseInput } from "@/lib/api/schemas";

const DESCRIPTION_MAX = 1000;

/** Title and description, shared by the new-course and edit-course dialogs. */
export function CourseFields({ form, idPrefix }: { form: UseFormReturn<CourseInput>; idPrefix: string }) {
  const description = useWatch({ control: form.control, name: "description" });
  const { errors } = form.formState;
  const titleId = `${idPrefix}-title`;
  const descriptionId = `${idPrefix}-description`;

  return (
    <FieldGroup>
      <Field data-invalid={!!errors.title || undefined}>
        <FieldLabel htmlFor={titleId}>Title</FieldLabel>
        <Input
          id={titleId}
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
          <FieldLabel htmlFor={descriptionId}>
            Description <span className="font-normal text-muted-foreground">(optional)</span>
          </FieldLabel>
          <span className="text-xs text-muted-foreground tabular-nums">
            {description.length}/{DESCRIPTION_MAX}
          </span>
        </div>
        <Textarea
          id={descriptionId}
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
  );
}
