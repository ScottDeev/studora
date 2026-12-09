import type { Metadata } from "next";

import { CourseDashboard } from "@/components/courses/course-dashboard";

export const metadata: Metadata = { title: "Courses" };

export default function DashboardPage() {
  return <CourseDashboard />;
}
