import { Suspense } from "react";

import { AppHeader } from "@/components/app/app-header";
import { AppSkeleton } from "@/components/app/app-skeleton";
import { AuthGate } from "@/components/auth/auth-gate";
import { UploadProvider } from "@/components/documents/upload-provider";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    // Suspense because AuthGate reads the pathname, which dynamic routes like /courses/[id] only know per request.
    <Suspense fallback={<AppSkeleton />}>
      <AuthGate fallback={<AppSkeleton />}>
        <UploadProvider>
          <AppHeader />
          {/* Full width: each page sets its own container (the workspace fills the screen). */}
          <main className="flex flex-1 flex-col">{children}</main>
        </UploadProvider>
      </AuthGate>
    </Suspense>
  );
}
