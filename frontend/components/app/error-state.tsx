"use client";

import { CircleAlert, ServerCrash, WifiOff, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Spinner } from "@/components/ui/spinner";
import { describeError, type ErrorKind } from "@/lib/api/errors";

const ICONS: Partial<Record<ErrorKind, LucideIcon>> = { offline: WifiOff, server: ServerCrash };

/** A failed load, explained in plain words, with a retry. `title` overrides the generic one ("Couldn't load your courses"). */
export function ErrorState({
  error,
  title,
  onRetry,
  retrying = false,
  children,
}: {
  error: unknown;
  title?: string;
  onRetry?: () => void;
  retrying?: boolean;
  /** Extra actions beside "Try again". */
  children?: ReactNode;
}) {
  const friendly = describeError(error);
  const Icon = ICONS[friendly.kind] ?? CircleAlert;
  // For connection and server problems the kind is the useful headline; otherwise say what failed.
  const heading =
    friendly.kind === "offline" || friendly.kind === "server" ? friendly.title : (title ?? friendly.title);

  return (
    <Empty className="border">
      <EmptyHeader>
        <EmptyMedia variant="icon" className="bg-destructive/10 text-destructive">
          <Icon />
        </EmptyMedia>
        <EmptyTitle>{heading}</EmptyTitle>
        <EmptyDescription>{friendly.description}</EmptyDescription>
      </EmptyHeader>
      <EmptyContent className="flex-row justify-center">
        {onRetry && (
          <Button variant="outline" onClick={onRetry} disabled={retrying} aria-busy={retrying}>
            {retrying && <Spinner aria-hidden />}
            Try again
          </Button>
        )}
        {children}
      </EmptyContent>
    </Empty>
  );
}
