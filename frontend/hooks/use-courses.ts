"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { describeError } from "@/lib/api/errors";
import { conversationsApi, countByCourse, coursesApi, documentsApi, pollWhileProcessing } from "@/lib/api/courses";
import type { Course, CourseInput } from "@/lib/api/schemas";
import { queryKeys } from "@/lib/query/keys";

/** Most recently updated first: the course you were just in is the one you want. */
function newestFirst(courses: Course[]): Course[] {
  return courses.toSorted((a, b) => b.updatedAt.localeCompare(a.updatedAt));
}

export function useCourses() {
  return useQuery({
    queryKey: queryKeys.courses.list(),
    queryFn: ({ signal }) => coursesApi.list(signal),
    select: newestFirst,
  });
}

export function useCourse(id: string) {
  const queryClient = useQueryClient();
  return useQuery<Course>({
    queryKey: queryKeys.courses.detail(id),
    queryFn: ({ signal }) => coursesApi.get(id, signal),
    // Coming from the dashboard, show the course from the list at once while it refreshes.
    placeholderData: () =>
      queryClient.getQueryData<Course[]>(queryKeys.courses.list())?.find((course) => course.id === id),
  });
}

/** Documents and conversations per course, or undefined until both lists have loaded. */
export function useCourseCounts() {
  const documents = useQuery({
    queryKey: queryKeys.documents.list(),
    queryFn: ({ signal }) => documentsApi.list(undefined, signal),
    refetchInterval: (query) => pollWhileProcessing(query.state.data), // keeps "Processing" on cards honest
  });
  const conversations = useQuery({
    queryKey: queryKeys.conversations.list(),
    queryFn: ({ signal }) => conversationsApi.list(undefined, signal),
  });
  if (!documents.data || !conversations.data) return undefined;
  return countByCourse(documents.data, conversations.data);
}

export function useCreateCourse() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CourseInput) => coursesApi.create(input),
    onSuccess: (course) => {
      queryClient.setQueryData<Course[]>(queryKeys.courses.list(), (old) => (old ? [...old, course] : old));
      queryClient.setQueryData(queryKeys.courses.detail(course.id), course);
    },
  });
}

/** Saves a new title or description, then puts the saved course into the list and the course page. */
export function useUpdateCourse() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: CourseInput }) => coursesApi.update(id, input),
    onSuccess: (course) => {
      queryClient.setQueryData<Course[]>(queryKeys.courses.list(), (old) =>
        old?.map((item) => (item.id === course.id ? course : item)),
      );
      queryClient.setQueryData(queryKeys.courses.detail(course.id), course);
    },
  });
}

/**
 * Removes the course from the list at once and puts it back if the API refuses.
 * The error toast lives here, not in the caller: the card that started the delete is already gone.
 */
export function useDeleteCourse() {
  const queryClient = useQueryClient();
  const listKey = queryKeys.courses.list();
  return useMutation({
    mutationFn: (course: Course) => coursesApi.remove(course.id),
    onMutate: async (course) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.courses.all });
      const previous = queryClient.getQueryData<Course[]>(listKey);
      queryClient.setQueryData<Course[]>(listKey, (old) => old?.filter((item) => item.id !== course.id));
      return { previous };
    },
    onError: (error, course, context) => {
      if (context?.previous) queryClient.setQueryData(listKey, context.previous);
      toast.error(`Couldn't delete "${course.title}"`, { description: describeError(error).description });
    },
    onSuccess: (_data, course) => {
      queryClient.removeQueries({ queryKey: queryKeys.courses.detail(course.id) });
      toast.success(`Deleted "${course.title}"`);
    },
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.courses.all }),
        queryClient.invalidateQueries({ queryKey: queryKeys.documents.all }),
        queryClient.invalidateQueries({ queryKey: queryKeys.conversations.all }),
      ]),
  });
}
