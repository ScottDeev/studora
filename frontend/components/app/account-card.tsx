"use client";

import { CircleAlert, CircleCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useMe } from "@/hooks/use-me";

/** Proves the whole chain works: Firebase token → API → verified user. */
export function AccountCard() {
  const me = useMe();

  return (
    <Card className="max-w-md">
      <CardHeader>
        <CardTitle>API connection</CardTitle>
        <CardDescription>How the Studora API sees you.</CardDescription>
      </CardHeader>
      <CardContent>
        {me.isPending && (
          <div className="flex flex-col gap-2">
            <Skeleton className="h-5 w-48" />
            <Skeleton className="h-5 w-24" />
          </div>
        )}

        {me.isError && (
          <div className="flex flex-col items-start gap-3">
            <p className="flex items-center gap-2 text-sm text-destructive">
              <CircleAlert className="size-4 shrink-0" />
              {me.error.message}
            </p>
            <Button variant="outline" size="sm" onClick={() => me.refetch()}>
              Try again
            </Button>
          </div>
        )}

        {me.isSuccess && (
          <dl className="grid grid-cols-[auto_1fr] items-center gap-x-6 gap-y-2 text-sm">
            <dt className="text-muted-foreground">Status</dt>
            <dd className="flex items-center gap-1.5 text-success">
              <CircleCheck className="size-4" />
              Connected
            </dd>
            <dt className="text-muted-foreground">User ID</dt>
            <dd className="truncate font-mono text-xs">{me.data.id}</dd>
            <dt className="text-muted-foreground">Plan</dt>
            <dd>
              <Badge variant="secondary" className="capitalize">
                {me.data.tier}
              </Badge>
            </dd>
          </dl>
        )}
      </CardContent>
    </Card>
  );
}
