import Link from "next/link";

import { UserMenu } from "@/components/app/user-menu";
import { CommandPalette } from "@/components/command/command-palette";
import { SearchButton } from "@/components/command/search-button";
import { CreateCourseDialog } from "@/components/courses/create-course-dialog";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";

export function AppHeader() {
  return (
    <header className="sticky top-0 z-40 border-b bg-background">
      <div className="mx-auto flex h-14 w-full max-w-[1440px] items-center justify-between gap-4 px-6 lg:px-10">
        <Link href="/dashboard" aria-label="Studora dashboard" className="rounded-lg">
          <Logo />
        </Link>
        <div className="flex items-center gap-1">
          <SearchButton />
          <ThemeToggle />
          <UserMenu />
        </div>
      </div>
      {/* App-wide overlays, opened through Redux from anywhere. */}
      <CommandPalette />
      <CreateCourseDialog />
    </header>
  );
}
