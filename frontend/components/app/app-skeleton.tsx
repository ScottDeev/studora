import { Skeleton } from "@/components/ui/skeleton";

/** The app shell's shape while Firebase restores the session, so nothing jumps when it arrives. */
export function AppSkeleton() {
  return (
    <div aria-busy className="flex flex-1 flex-col">
      <span className="sr-only">Loading</span>
      <div className="border-b">
        <div className="mx-auto flex h-14 w-full max-w-[1440px] items-center justify-between px-6 lg:px-10">
          <Skeleton className="h-8 w-28" />
          <Skeleton className="size-8 rounded-full" />
        </div>
      </div>
      <div className="mx-auto w-full max-w-[1440px] px-6 py-10 lg:px-10">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="mt-3 h-5 w-80" />
      </div>
    </div>
  );
}
