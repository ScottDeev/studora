"use client";

import { LogOut } from "lucide-react";
import { toast } from "sonner";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useMe } from "@/hooks/use-me";
import { signOut } from "@/lib/firebase/auth";
import { useAppSelector } from "@/lib/store";

/** Up to two initials from the name, else the first letter of the email. */
export function initials(displayName: string | null, email: string | null): string {
  const words = displayName?.trim().split(/\s+/).filter(Boolean) ?? [];
  if (words.length)
    return words
      .map((word) => word[0])
      .join("")
      .slice(0, 2)
      .toUpperCase();
  return (email?.[0] ?? "?").toUpperCase();
}

export function UserMenu() {
  const user = useAppSelector((state) => state.session.user);
  const me = useMe(); // the tier comes from the API, never from the token
  if (!user) return null;

  async function onSignOut() {
    try {
      await signOut(); // AuthGate sends the user to /login once the state changes
    } catch {
      toast.error("Couldn't sign out. Try again.");
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="rounded-full" aria-label="Account menu">
          <Avatar>
            {user.photoURL && <AvatarImage src={user.photoURL} alt="" referrerPolicy="no-referrer" />}
            <AvatarFallback className="bg-primary/10 text-xs font-medium text-primary">
              {initials(user.displayName, user.email)}
            </AvatarFallback>
          </Avatar>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuLabel className="flex flex-col gap-0.5 font-normal">
          {user.displayName && <span className="truncate font-medium text-foreground">{user.displayName}</span>}
          <span className="truncate text-muted-foreground">{user.email}</span>
          {me.data && (
            <span className="mt-1.5 flex flex-wrap items-center gap-1.5">
              <Badge variant="secondary" className="capitalize">
                {me.data.tier} plan
              </Badge>
              <span className="text-xs text-muted-foreground">
                {me.data.model}
                {me.data.tier === "free" && " (open-weight)"}
              </span>
            </span>
          )}
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={onSignOut}>
          <LogOut />
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
