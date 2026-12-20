"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { TopCommandBar } from "@/components/layout/TopCommandBar";
import { CoPilotDrawer } from "@/components/workspace/CoPilotDrawer";
import { useApp } from "@/components/app/app-context";

export function AppFrame({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { copilotOpen, selectedInvoice, setCopilotOpen } = useApp();
  const inWorkspace = pathname.startsWith("/invoices");
  return (
    <div className="min-h-screen bg-background text-foreground">
      <TopCommandBar />
      <main className="min-h-[calc(100vh-56px)]">{children}</main>
      {copilotOpen && !inWorkspace && (
        <div className="fixed bottom-4 right-4 top-[68px] z-40 w-[340px] max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-border shadow-2xl">
          <CoPilotDrawer invoice={selectedInvoice} onClose={() => setCopilotOpen(false)} />
        </div>
      )}
    </div>
  );
}
