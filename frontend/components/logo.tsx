import { cn } from "@/lib/utils";

/** The wordmark: a small indigo mark and the name. */
export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 font-semibold tracking-tight", className)}>
      <span aria-hidden className="grid size-6 place-items-center rounded-md bg-primary text-primary-foreground">
        <svg viewBox="0 0 16 16" className="size-3.5" fill="currentColor">
          <path d="M3 3.5A1.5 1.5 0 0 1 4.5 2H8v12H4.5A1.5 1.5 0 0 1 3 12.5v-9Zm6.5-1.5H12a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H9.5V2Z" />
        </svg>
      </span>
      Studora
    </span>
  );
}
