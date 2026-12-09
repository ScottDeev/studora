"use client";

import { useAppSelector } from "@/lib/store";

export function DashboardGreeting() {
  const user = useAppSelector((state) => state.session.user);
  const firstName = user?.displayName?.trim().split(/\s+/)[0];
  return (
    <div className="flex flex-col gap-1">
      <h1 className="text-2xl font-semibold tracking-tight">{firstName ? `Welcome, ${firstName}` : "Welcome"}</h1>
      <p className="text-muted-foreground">Your courses will live here. Creating them comes in the next step.</p>
    </div>
  );
}
