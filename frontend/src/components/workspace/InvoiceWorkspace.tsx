"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Check,
  FileText,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Save,
  X,
} from "lucide-react";
import { useApp } from "@/components/app/app-context";
import { InvoiceQueue } from "@/components/workspace/InvoiceQueue";
import { PipelineStepper } from "@/components/workspace/PipelineStepper";
import { PdfViewer } from "@/components/workspace/PdfViewer";
import { ExtractionPanel, type PanelTab } from "@/components/workspace/ExtractionPanel";
import { CoPilotDrawer } from "@/components/workspace/CoPilotDrawer";
import { StatusBadge } from "@/components/workspace/StatusBadge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { Citation, InvoiceRecord, ValidationFinding } from "@/types/invoice";

export function InvoiceWorkspace({ invoiceId }: { invoiceId?: string }) {
  const router = useRouter();
  const { invoices, selectedInvoice, selectedInvoiceId, setSelectedInvoiceId, loading, copilotOpen, setCopilotOpen, saveInvoice, approve, reject } = useApp();
  const [draftState, setDraftState] = useState<{ invoiceId: string; invoice: InvoiceRecord } | null>(null);
  const [tab, setTab] = useState<PanelTab>("extracted");
  const [queueOpen, setQueueOpen] = useState(false);
  const [queueCollapsed, setQueueCollapsed] = useState(false);
  const [focus, setFocus] = useState<{ target: string; page: number } | null>(null);
  const [actionBusy, setActionBusy] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (invoiceId) setSelectedInvoiceId(invoiceId);
    else if (!selectedInvoiceId && invoices.length) setSelectedInvoiceId(invoices[0].id);
  }, [invoiceId, invoices, selectedInvoiceId, setSelectedInvoiceId]);

  const activeInvoice = invoiceId
    ? invoices.find((invoice) => invoice.id === invoiceId) ?? null
    : selectedInvoice ?? invoices[0] ?? null;

  const storedDraft = activeInvoice && draftState?.invoiceId === activeInvoice.id
    ? draftState.invoice
    : null;
  const draft = activeInvoice && storedDraft?.status !== "processing" && storedDraft
    ? storedDraft
    : activeInvoice;

  const updateDraft = useCallback((changes: Partial<InvoiceRecord>) => {
    if (!activeInvoice) return;
    setDraftState((current) => {
      const existing = current?.invoiceId === activeInvoice.id && current.invoice.status !== "processing"
        ? current.invoice
        : activeInvoice;
      return { invoiceId: activeInvoice.id, invoice: { ...existing, ...changes } };
    });
  }, [activeInvoice]);

  const dirty = useMemo(() => !!activeInvoice && !!draft && JSON.stringify(activeInvoice) !== JSON.stringify(draft), [activeInvoice, draft]);

  const selectInvoice = useCallback((invoice: InvoiceRecord) => {
    setSelectedInvoiceId(invoice.id);
    setQueueOpen(false);
    setFocus(null);
    router.push(`/invoices/${invoice.id}`);
  }, [router, setFocus, setSelectedInvoiceId]);

  const showNotice = useCallback((message: string) => {
    setNotice(message);
    window.setTimeout(() => setNotice(""), 2500);
  }, []);

  const editableFields = (record: InvoiceRecord) => ({
    vendor: record.vendor,
    vendorTaxId: record.vendorTaxId,
    invoiceNumber: record.invoiceNumber,
    issueDate: record.issueDate,
    dueDate: record.dueDate,
    currency: record.currency,
    subtotal: record.subtotal,
    tax: record.tax,
    total: record.total,
    lineItems: record.lineItems,
  });

  const approveNow = useCallback(async (saveEdits: boolean) => {
    if (!activeInvoice) return;
    setActionBusy(true);
    try {
      if (saveEdits && dirty && draft) await saveInvoice(activeInvoice.id, editableFields(draft));
      const updated = await approve(activeInvoice.id);
      setDraftState({ invoiceId: activeInvoice.id, invoice: updated });
      showNotice("Invoice approved");
    } finally {
      setActionBusy(false);
    }
  }, [activeInvoice, dirty, draft, saveInvoice, approve, showNotice]);

  const rejectNow = useCallback(async () => {
    if (!activeInvoice) return;
    setActionBusy(true);
    try {
      const updated = await reject(activeInvoice.id);
      setDraftState({ invoiceId: activeInvoice.id, invoice: updated });
      showNotice("Invoice moved to discrepancy");
    } finally {
      setActionBusy(false);
    }
  }, [activeInvoice, reject, showNotice]);

  useEffect(() => {
    const keyAction = (event: KeyboardEvent) => {
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      const target = event.target as HTMLElement;
      if (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable) return;
      if (actionBusy) return;
      if (event.key.toLowerCase() === "a" && activeInvoice?.status !== "approved") void approveNow(false);
      if (event.key.toLowerCase() === "r" && activeInvoice?.status !== "discrepancy") void rejectNow();
    };
    window.addEventListener("keydown", keyAction);
    return () => window.removeEventListener("keydown", keyAction);
  }, [activeInvoice, actionBusy, approveNow, rejectNow]);

  const changeCitation = (citation: Citation) => {
    if (citation.type === "field" && invoices.some((invoice) => invoice.id === citation.id)) {
      const targetInvoice = invoices.find((invoice) => invoice.id === citation.id);
      if (targetInvoice) selectInvoice(targetInvoice);
      return;
    }
    if (citation.type === "finding") {
      setTab("validation");
      const finding = activeInvoice?.validation.findings.find((item) => item.id === citation.id);
      if (finding) setFocus({ target: finding.lineItemId ?? (finding.field === "total" ? "total" : ""), page: finding.evidence[0]?.page ?? 1 });
    } else if (citation.type === "line_item") {
      setTab("extracted");
      setFocus({ target: citation.id, page: 1 });
    } else {
      setTab("extracted");
      setFocus({ target: citation.id, page: 1 });
    }
  };

  const selectEvidence = (finding: ValidationFinding) => {
    setTab("extracted");
    setFocus({ target: finding.lineItemId ?? (finding.field === "total" ? "total" : ""), page: finding.evidence[0]?.page ?? 1 });
  };

  if (loading && !invoices.length) return <div className="flex min-h-[calc(100vh-56px)] items-center justify-center text-xs text-muted-foreground"><span className="mr-2 size-4 animate-spin rounded-full border-2 border-sky-400 border-r-transparent" />Loading invoice workspace…</div>;
  if (!activeInvoice || !draft) return <div className="flex min-h-[calc(100vh-56px)] flex-col items-center justify-center gap-3 text-center"><FileText className="size-8 text-muted-foreground" /><p className="text-sm font-medium">Invoice not found</p><p className="text-xs text-muted-foreground">This mock invoice may have been removed from the queue.</p><Button variant="outline" onClick={() => router.push("/invoices")}>Return to queue</Button></div>;

  return (
    <div className={cn("relative min-h-[calc(100vh-56px)] xl:grid xl:h-[calc(100vh-56px)] xl:min-h-[680px]", queueCollapsed ? (copilotOpen ? "xl:grid-cols-[minmax(0,1fr)_310px]" : "xl:grid-cols-[minmax(0,1fr)]") : (copilotOpen ? "xl:grid-cols-[245px_minmax(0,1fr)_310px]" : "xl:grid-cols-[245px_minmax(0,1fr)]"))}>
      {!queueCollapsed && <div className="hidden min-h-0 xl:block"><InvoiceQueue activeId={activeInvoice.id} onSelect={selectInvoice} /></div>}
      {queueOpen && <div className="fixed inset-y-14 left-0 z-40 w-[280px] shadow-2xl xl:hidden"><InvoiceQueue activeId={activeInvoice.id} onSelect={selectInvoice} onClose={() => setQueueOpen(false)} /></div>}

      <section className="flex min-h-[calc(100vh-56px)] min-w-0 flex-col xl:min-h-0">
        <header className="flex h-11 shrink-0 items-center justify-between border-b border-border px-3 sm:px-4">
          <div className="flex min-w-0 items-center gap-2"><Button variant="ghost" size="icon" className="size-7 xl:hidden" onClick={() => setQueueOpen(!queueOpen)} aria-label="Open invoice queue"><Menu /></Button><Button variant="ghost" size="icon" className="hidden size-7 xl:inline-flex" onClick={() => setQueueCollapsed(!queueCollapsed)} aria-label="Toggle invoice queue">{queueCollapsed ? <PanelLeftOpen /> : <PanelLeftClose />}</Button><span className="hidden text-[10px] text-muted-foreground sm:inline">Invoices</span><span className="hidden text-zinc-700 sm:inline">/</span><span className="truncate text-[10px] font-medium">{activeInvoice.vendor}</span><span className="hidden text-zinc-700 md:inline">/</span><span className="mono hidden text-[9px] text-muted-foreground md:inline">{activeInvoice.invoiceNumber}</span></div>
          <div className="flex items-center gap-2"><span className="hidden items-center gap-1 text-[9px] text-muted-foreground md:flex"><span className="size-1.5 rounded-full bg-emerald-400" />Mock session</span><StatusBadge status={activeInvoice.status} /></div>
        </header>
        <PipelineStepper steps={activeInvoice.pipeline} />
        {dirty && <div className="flex h-7 shrink-0 items-center gap-2 border-b border-amber-500/15 bg-amber-500/[0.045] px-4 text-[9px] text-amber-200/80"><AlertTriangle className="size-3" />Unsaved edits · Save Edits &amp; Approve to keep these changes</div>}

        <div className="grid min-h-0 flex-1 grid-cols-1 xl:grid-cols-2">
          <PdfViewer invoice={activeInvoice} highlight={focus?.target} focusPage={focus?.page} />
          <ExtractionPanel invoice={draft} onChange={updateDraft} tab={tab} onTabChange={setTab} onEvidenceSelect={selectEvidence} />
        </div>

        <footer className="sticky bottom-0 z-20 flex min-h-[64px] shrink-0 items-center justify-between gap-3 border-t border-border bg-card/95 px-3 py-2.5 backdrop-blur-xl sm:px-4">
          <div className="hidden min-w-0 items-center gap-2 sm:flex"><span className="flex size-7 items-center justify-center rounded-md border border-border bg-background text-muted-foreground"><FileText className="size-3.5" /></span><span className="min-w-0"><span className="block text-[9px] font-medium">{activeInvoice.filename}</span><span className="mono mt-0.5 block text-[8px] text-muted-foreground">{activeInvoice.pageCount} pages · {(activeInvoice.confidence * 100).toFixed(1)}% confidence</span></span></div>
          <div className="ml-auto flex items-center gap-2"><span className="hidden text-[9px] text-muted-foreground lg:inline">Review decision</span><Button variant="destructive" size="sm" className="h-8 px-2.5 text-[10px]" onClick={() => void rejectNow()} disabled={actionBusy || activeInvoice.status === "discrepancy"}><X className="size-3.5" /><span className="hidden sm:inline">Reject</span><kbd className="mono hidden rounded bg-rose-500/10 px-1 py-0.5 text-[8px] sm:inline">R</kbd></Button><Button variant="success" size="sm" className="h-8 px-2.5 text-[10px]" onClick={() => void approveNow(false)} disabled={actionBusy || activeInvoice.status === "approved"}><Check className="size-3.5" /><span className="hidden sm:inline">Approve</span><kbd className="mono hidden rounded bg-black/10 px-1 py-0.5 text-[8px] sm:inline">A</kbd></Button><Button size="sm" className="h-8 bg-sky-400 px-2.5 text-[10px] font-semibold text-zinc-950 hover:bg-sky-300" onClick={() => void approveNow(true)} disabled={actionBusy || activeInvoice.status === "approved"}>{actionBusy ? <span className="size-3 animate-spin rounded-full border-2 border-zinc-900 border-r-transparent" /> : <><Save className="size-3.5" /><span className="hidden md:inline">Save Edits &amp; Approve</span><span className="md:hidden">Save &amp; Approve</span></>}</Button></div>
        </footer>
      </section>

      {copilotOpen && <aside className="hidden min-h-0 border-l border-border xl:flex"><CoPilotDrawer key={activeInvoice.id} invoice={activeInvoice} onClose={() => setCopilotOpen(false)} onCitation={changeCitation} /></aside>}
      {copilotOpen && <div className="fixed bottom-3 right-3 top-[68px] z-40 w-[340px] max-w-[calc(100vw-1.5rem)] overflow-hidden rounded-xl border border-border shadow-2xl xl:hidden"><CoPilotDrawer key={activeInvoice.id} invoice={activeInvoice} onClose={() => setCopilotOpen(false)} onCitation={changeCitation} /></div>}
      {notice && <div className="fixed bottom-20 left-1/2 z-50 -translate-x-1/2 rounded-lg border border-border bg-card px-3 py-2 text-xs shadow-xl">{notice}</div>}
      {queueCollapsed && <button onClick={() => setQueueCollapsed(false)} className="fixed bottom-20 left-4 z-20 hidden items-center gap-2 rounded-md border border-border bg-card px-3 py-2 text-[10px] shadow-lg xl:flex"><PanelLeftOpen className="size-3.5" />Show queue</button>}
    </div>
  );
}
