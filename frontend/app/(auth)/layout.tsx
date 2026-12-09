import Link from "next/link";

import { AuthShowcase } from "@/components/auth/auth-showcase";
import { GuestRedirect } from "@/components/auth/guest-redirect";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="grid flex-1 lg:grid-cols-2">
      <div className="flex flex-col px-6 py-5 lg:px-10">
        <header className="flex items-center justify-between">
          <Link href="/" aria-label="Studora home" className="rounded-lg">
            <Logo />
          </Link>
          <ThemeToggle />
        </header>
        <main className="flex flex-1 items-center justify-center py-12">
          <div className="w-full max-w-sm">{children}</div>
        </main>
      </div>

      <aside className="hidden items-center justify-center border-l bg-muted/40 p-10 lg:flex">
        <AuthShowcase />
      </aside>

      <GuestRedirect />
    </div>
  );
}
