import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AppFrame } from "@/components/layout/app-frame";
import { AppProvider } from "@/components/app/app-context";
import { ThemeProvider } from "@/components/theme-provider";
import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "./globals.css";

export const metadata: Metadata = {
  title: "DocuFlow AI — Invoice Operations",
  description: "Invoice processing and human review workspace.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen antialiased">
        <ThemeProvider>
          <AppProvider>
            <AppFrame>{children}</AppFrame>
          </AppProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
