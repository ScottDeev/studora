"use client";

import { useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useStore } from "react-redux";

import { uploadDocument } from "@/lib/api/upload";
import type { AppStore } from "@/lib/store";
import { useAppSelector } from "@/lib/store";
import { createUploadManager, type UploadManager } from "@/lib/uploads/manager";

const UploadContext = createContext<UploadManager | null>(null);

/** One upload queue for the signed-in app, so uploads survive moving between pages. */
export function UploadProvider({ children }: { children: ReactNode }) {
  const store = useStore() as AppStore;
  const queryClient = useQueryClient();
  const [manager] = useState(() =>
    createUploadManager({ dispatch: store.dispatch, getState: store.getState, queryClient, upload: uploadDocument }),
  );

  const signedIn = useAppSelector((state) => state.session.status === "signedIn");
  const sending = useAppSelector((state) => state.uploads.items.some((item) => item.status !== "failed"));

  useEffect(() => {
    if (!signedIn) manager.cancelAll();
  }, [signedIn, manager]);

  // Closing the tab would lose files still sending: ask first.
  useEffect(() => {
    if (!sending) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [sending]);

  return <UploadContext.Provider value={manager}>{children}</UploadContext.Provider>;
}

export function useUploadManager(): UploadManager {
  const manager = useContext(UploadContext);
  if (!manager) throw new Error("useUploadManager must be used inside UploadProvider");
  return manager;
}
