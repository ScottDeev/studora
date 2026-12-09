import type { Metadata } from "next";

import { AccountCard } from "@/components/app/account-card";
import { DashboardGreeting } from "@/components/app/dashboard-greeting";

export const metadata: Metadata = { title: "Dashboard" };

export default function DashboardPage() {
  return (
    <div className="flex flex-col gap-8">
      <DashboardGreeting />
      <AccountCard />
    </div>
  );
}
