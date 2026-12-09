import { cn } from "@/lib/utils";

/** The mark on its own: a gradient tile with an open book and a spark above the spine. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "relative grid size-8 place-items-center rounded-[10px] bg-linear-to-br from-indigo-500 to-violet-600 text-white shadow-md ring-1 shadow-indigo-500/30 ring-white/15 ring-inset",
        className,
      )}
    >
      <svg
        viewBox="0 0 24 24"
        className="size-5"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M12 9.5C10.2 8.2 8 7.5 5 7.5v11c3 0 5.2.7 7 2" />
        <path d="M12 9.5c1.8-1.3 4-2 7-2v11c-3 0-5.2.7-7 2" />
        <path d="M12 9.5v11" />
        <path
          d="M12 1.6l.75 1.65L14.4 4l-1.65.75L12 6.4l-.75-1.65L9.6 4l1.65-.75Z"
          fill="currentColor"
          strokeWidth={0.6}
        />
      </svg>
    </span>
  );
}

/** The full logo: mark plus wordmark. */
export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <LogoMark />
      <span className="text-lg font-semibold tracking-tight">Studora</span>
    </span>
  );
}
