import type { Metadata } from "next";

import { CourseWorkspace } from "@/components/courses/course-workspace";

// The real title is set by CourseWorkspace once the course loads (it needs the user's token).
export const metadata: Metadata = { title: "Course" };

export default function CoursePage() {
  return <CourseWorkspace />;
}
