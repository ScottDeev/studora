import type { Metadata } from "next";

import { CourseDashboard } from "@/components/courses/course-dashboard";

export const metadata: Metadata = { title: "Courses" };

export default function DashboardPage() {
  return (
    <div className="mx-auto w-full max-w-[1440px] px-6 py-10 lg:px-10">
      <CourseDashboard />
    </div>
  );
}
