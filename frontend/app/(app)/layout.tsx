import { Suspense } from "react";

import { AppHeader } from "@/components/app/app-header";
import { AppSkeleton } from "@/components/app/app-skeleton";
import { AuthGate } from "@/components/auth/auth-gate";
import { UploadProvider } from "@/components/documents/upload-provider";
import { FeedbackPrompt } from "@/components/feedback/feedback-prompt";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    // Suspense because AuthGate reads the pathname, which dynamic routes like /courses/[id] only know per request.
    <Suspense fallback={<AppSkeleton />}>
      <AuthGate fallback={<AppSkeleton />}>
        <UploadProvider>
          {/* First stop for keyboard users: past the header, straight to the page. */}
          <a
            href="#main"
            className="sr-only z-50 rounded-md bg-background px-3 py-2 text-sm font-medium shadow-md ring-2 ring-ring focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
          >
            Skip to content
          </a>
          <AppHeader />
          {/* Full width: each page sets its own container (the workspace fills the screen). */}
          <main id="main" tabIndex={-1} className="flex flex-1 flex-col outline-none">
            {children}
          </main>
          <FeedbackPrompt />
        </UploadProvider>
      </AuthGate>
    </Suspense>
  );
}
