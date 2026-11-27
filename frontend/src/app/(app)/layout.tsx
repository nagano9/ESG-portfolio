"use client";
import { AppShell } from "@/components/AppShell";
import { DialogProvider } from "@/components/Dialog";
import { AuthProvider } from "@/lib/auth";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <DialogProvider>
        <AppShell>{children}</AppShell>
      </DialogProvider>
    </AuthProvider>
  );
}
