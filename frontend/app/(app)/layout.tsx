import { Suspense } from "react";

import { AppHeader } from "@/components/app/app-header";
import { AppSkeleton } from "@/components/app/app-skeleton";
import { AuthGate } from "@/components/auth/auth-gate";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    // Suspense because AuthGate reads the pathname, which dynamic routes like /courses/[id] only know per request.
    <Suspense fallback={<AppSkeleton />}>
      <AuthGate fallback={<AppSkeleton />}>
        <AppHeader />
        <main className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col px-6 py-10 lg:px-10">{children}</main>
      </AuthGate>
    </Suspense>
  );
}
