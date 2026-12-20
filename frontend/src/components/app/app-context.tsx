"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { approveInvoice, askCopilot, listInvoices, rejectInvoice, updateInvoice, uploadInvoice } from "@/lib/api";
import type { CopilotReply, InvoiceRecord } from "@/types/invoice";

interface AppContextValue {
  invoices: InvoiceRecord[];
  selectedInvoice: InvoiceRecord | null;
  selectedInvoiceId: string | null;
  setSelectedInvoiceId: (id: string | null) => void;
  refreshInvoices: () => Promise<void>;
  saveInvoice: (id: string, changes: Parameters<typeof updateInvoice>[1]) => Promise<InvoiceRecord>;
  approve: (id: string) => Promise<InvoiceRecord>;
  reject: (id: string) => Promise<InvoiceRecord>;
  upload: (file: File) => Promise<InvoiceRecord>;
  ask: (prompt: string, allInvoices?: boolean) => Promise<CopilotReply>;
  copilotOpen: boolean;
  setCopilotOpen: (open: boolean) => void;
  loading: boolean;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [invoices, setInvoices] = useState<InvoiceRecord[]>([]);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState<string | null>(null);
  const [copilotOpen, setCopilotOpen] = useState(true);
  const [loading, setLoading] = useState(true);

  const refreshInvoices = useCallback(async () => {
    const records = await listInvoices();
    setInvoices(records);
    setLoading(false);
  }, []);

  useEffect(() => {
    void Promise.resolve().then(refreshInvoices);
  }, [refreshInvoices]);
  useEffect(() => {
    if (!invoices.some((invoice) => invoice.status === "processing")) return;
    const interval = window.setInterval(() => { void refreshInvoices(); }, 1400);
    return () => window.clearInterval(interval);
  }, [invoices, refreshInvoices]);

  const selectedInvoice = invoices.find((invoice) => invoice.id === selectedInvoiceId) ?? null;

  const value = useMemo<AppContextValue>(() => ({
    invoices,
    selectedInvoice,
    selectedInvoiceId,
    setSelectedInvoiceId,
    refreshInvoices,
    async saveInvoice(id, changes) {
      const updated = await updateInvoice(id, changes);
      setInvoices((current) => current.map((invoice) => invoice.id === id ? updated : invoice));
      return updated;
    },
    async approve(id) {
      const updated = await approveInvoice(id);
      setInvoices((current) => current.map((invoice) => invoice.id === id ? updated : invoice));
      return updated;
    },
    async reject(id) {
      const updated = await rejectInvoice(id);
      setInvoices((current) => current.map((invoice) => invoice.id === id ? updated : invoice));
      return updated;
    },
    async upload(file) {
      const created = await uploadInvoice(file);
      setInvoices((current) => [created, ...current.filter((invoice) => invoice.id !== created.id)]);
      setSelectedInvoiceId(created.id);
      return created;
    },
    ask(prompt, allInvoices = false) { return askCopilot(prompt, selectedInvoice, allInvoices); },
    copilotOpen,
    setCopilotOpen,
    loading,
  }), [invoices, selectedInvoice, selectedInvoiceId, refreshInvoices, copilotOpen, loading]);

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) throw new Error("useApp must be used within AppProvider.");
  return context;
}
