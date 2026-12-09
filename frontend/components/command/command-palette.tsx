"use client";

import { LayoutGrid, LogOut, Monitor, Moon, Plus, Sun } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect } from "react";
import { toast } from "sonner";

import { CourseMonogram } from "@/components/courses/course-card";
import {
  Command,
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from "@/components/ui/command";
import { useCourses } from "@/hooks/use-courses";
import { signOut } from "@/lib/firebase/auth";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setCommandOpen, setCreateCourseOpen, toggleCommand } from "@/lib/store/ui-slice";

/** ⌘K / Ctrl+K: jump to a course or run an action from anywhere in the app. */
export function CommandPalette() {
  const open = useAppSelector((state) => state.ui.commandOpen);
  const dispatch = useAppDispatch();
  const router = useRouter();
  const { setTheme } = useTheme();
  const courses = useCourses();

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key.toLowerCase() === "k" && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        dispatch(toggleCommand());
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [dispatch]);

  function run(action: () => void) {
    dispatch(setCommandOpen(false));
    action();
  }

  return (
    <CommandDialog
      open={open}
      onOpenChange={(next) => dispatch(setCommandOpen(next))}
      title="Command palette"
      description="Jump to a course or run an action"
    >
      <Command>
        <CommandInput placeholder="Search courses and actions…" />
        <CommandList>
          <CommandEmpty>Nothing matches that.</CommandEmpty>

          {!!courses.data?.length && (
            <>
              <CommandGroup heading="Courses">
                {courses.data.map((course) => (
                  <CommandItem
                    key={course.id}
                    value={`course ${course.id}`}
                    keywords={[course.title, course.description]}
                    onSelect={() => run(() => router.push(`/courses/${course.id}`))}
                  >
                    <CourseMonogram title={course.title} className="size-6 rounded-md text-xs" />
                    <span className="truncate">{course.title}</span>
                  </CommandItem>
                ))}
              </CommandGroup>
              <CommandSeparator />
            </>
          )}

          <CommandGroup heading="Actions">
            {/* setCreateCourseOpen closes the palette itself, so the dialog takes focus cleanly. */}
            <CommandItem onSelect={() => dispatch(setCreateCourseOpen(true))}>
              <Plus />
              New course
            </CommandItem>
            <CommandItem onSelect={() => run(() => router.push("/dashboard"))}>
              <LayoutGrid />
              Go to dashboard
            </CommandItem>
          </CommandGroup>
          <CommandSeparator />

          <CommandGroup heading="Theme">
            <CommandItem onSelect={() => run(() => setTheme("light"))}>
              <Sun />
              Light theme
            </CommandItem>
            <CommandItem onSelect={() => run(() => setTheme("dark"))}>
              <Moon />
              Dark theme
            </CommandItem>
            <CommandItem onSelect={() => run(() => setTheme("system"))}>
              <Monitor />
              System theme
            </CommandItem>
          </CommandGroup>
          <CommandSeparator />

          <CommandGroup heading="Account">
            <CommandItem
              onSelect={() => run(() => signOut().catch(() => toast.error("Couldn't sign out. Try again.")))}
            >
              <LogOut />
              Sign out
            </CommandItem>
          </CommandGroup>
        </CommandList>
      </Command>
    </CommandDialog>
  );
}
