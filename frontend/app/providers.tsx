"use client";

import { ThemeProvider } from "next-themes";
import type { ReactNode } from "react";

import { AuthListener } from "@/components/auth/auth-listener";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryProvider } from "@/lib/query/query-provider";
import { StoreProvider } from "@/lib/store/store-provider";

/** Everything client-side the app needs, in one place: theme, server-state cache, client store, auth sync, tooltips, toasts. */
export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <QueryProvider>
        <StoreProvider>
          <AuthListener />
          <TooltipProvider delayDuration={300}>
            {children}
            <Toaster position="bottom-right" />
          </TooltipProvider>
        </StoreProvider>
      </QueryProvider>
    </ThemeProvider>
  );
}
