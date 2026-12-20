"use client";

import { useEffect, useMemo, useState } from "react";
import { Search, SlidersHorizontal, X } from "lucide-react";
import { useApp } from "@/components/app/app-context";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/workspace/StatusBadge";
import { formatMoney } from "@/lib/utils";
import type { InvoiceRecord, InvoiceStatus } from "@/types/invoice";

type Filter = "all" | "needs_review" | "approved" | "discrepancy";
const filters: { id: Filter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "needs_review", label: "Needs Review" },
  { id: "approved", label: "Approved" },
  { id: "discrepancy", label: "Discrepancy" },
];

export function InvoiceQueue({ activeId, onSelect, onClose }: { activeId: string | null; onSelect: (invoice: InvoiceRecord) => void; onClose?: () => void }) {
  const { invoices } = useApp();
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const filtered = useMemo(() => invoices.filter((invoice) => {
    const matchesStatus = filter === "all" || invoice.status === filter;
    const value = query.toLowerCase().trim();
    const matchesQuery = !value || [invoice.vendor, invoice.invoiceNumber, invoice.filename].some((part) => part.toLowerCase().includes(value));
    return matchesStatus && matchesQuery;
  }).toSorted((a, b) => b.receivedAt.localeCompare(a.receivedAt)), [invoices, filter, query]);

  useEffect(() => {
    const navigate = (event: KeyboardEvent) => {
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      const element = event.target as HTMLElement;
      if (["INPUT", "TEXTAREA"].includes(element.tagName) || element.isContentEditable) return;
      if (event.key.toLowerCase() !== "j" && event.key.toLowerCase() !== "k") return;
      if (!filtered.length) return;
      event.preventDefault();
      const current = filtered.findIndex((invoice) => invoice.id === activeId);
      const direction = event.key.toLowerCase() === "j" ? 1 : -1;
      const next = current === -1
        ? direction > 0 ? 0 : filtered.length - 1
        : (current + direction + filtered.length) % filtered.length;
      if (filtered[next]) onSelect(filtered[next]);
    };
    window.addEventListener("keydown", navigate);
    return () => window.removeEventListener("keydown", navigate);
  }, [filtered, activeId, onSelect]);

  const countFor = (status: InvoiceStatus) => invoices.filter((invoice) => invoice.status === status).length;

  return (
    <aside className="flex h-full min-h-0 w-full flex-col border-r border-border bg-background/80">
      <div className="flex h-[54px] shrink-0 items-center justify-between border-b border-border px-4">
        <div><p className="text-xs font-semibold">Invoice queue</p><p className="mono mt-0.5 text-[9px] text-muted-foreground">{invoices.length} DOCUMENTS</p></div>
        {onClose && <Button variant="ghost" size="icon" className="size-7 lg:hidden" onClick={onClose} aria-label="Close invoice queue"><X /></Button>}
      </div>
      <div className="border-b border-border px-3 py-3">
        <div className="relative"><Search className="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" /><Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Filter invoices..." className="h-8 border-transparent bg-secondary/70 pl-8 text-[11px] focus-visible:border-border" /><SlidersHorizontal className="absolute right-2.5 top-1/2 size-3 -translate-y-1/2 text-muted-foreground/70" /></div>
        <div className="custom-scrollbar mt-3 flex gap-1 overflow-x-auto pb-0.5">
          {filters.map((item) => {
            const count = item.id === "all" ? invoices.length : countFor(item.id);
            return <button key={item.id} onClick={() => setFilter(item.id)} className={`flex h-7 shrink-0 items-center gap-1.5 rounded px-2 text-[10px] font-medium transition ${filter === item.id ? "bg-secondary text-foreground" : "text-muted-foreground hover:bg-accent hover:text-foreground"}`}>
              {item.label}<span className={`mono text-[9px] ${filter === item.id ? "text-sky-300" : "text-muted-foreground/70"}`}>{count}</span>
            </button>;
          })}
        </div>
      </div>
      <div className="custom-scrollbar min-h-0 flex-1 space-y-1.5 overflow-y-auto p-2.5">
        {filtered.map((invoice) => <InvoiceQueueCard key={invoice.id} invoice={invoice} active={invoice.id === activeId} onClick={() => onSelect(invoice)} />)}
        {!filtered.length && <div className="px-3 py-12 text-center"><p className="text-xs text-muted-foreground">No invoices match this filter.</p><button className="mt-2 text-[10px] text-sky-300" onClick={() => { setFilter("all"); setQuery(""); }}>Clear filters</button></div>}
      </div>
      <div className="flex h-10 shrink-0 items-center justify-between border-t border-border px-3 text-[9px] text-muted-foreground"><span className="flex gap-1"><kbd className="mono rounded border border-border px-1">J</kbd><kbd className="mono rounded border border-border px-1">K</kbd> navigate</span><span>Updated just now</span></div>
    </aside>
  );
}

function InvoiceQueueCard({ invoice, active, onClick }: { invoice: InvoiceRecord; active: boolean; onClick: () => void }) {
  return (
    <button onClick={onClick} className={`w-full rounded-lg border p-3 text-left transition ${active ? "border-sky-400/40 bg-sky-400/[0.055] shadow-[inset_2px_0_0_#38bdf8]" : "border-transparent bg-transparent hover:border-border hover:bg-accent/70"}`}>
      <div className="flex items-start justify-between gap-2"><span className="min-w-0 truncate text-[11px] font-semibold">{invoice.vendor}</span><StatusBadge status={invoice.status} compact /></div>
      <p className="mono mt-1 truncate text-[9px] text-muted-foreground">{invoice.invoiceNumber}</p>
      <div className="mt-3 flex items-end justify-between gap-2"><span className="mono text-[11px] font-medium">{formatMoney(invoice.total, invoice.currency)}</span><Badge variant={invoice.confidence >= 0.95 ? "success" : invoice.confidence >= 0.85 ? "info" : "warning"} className="mono px-1.5 text-[9px]">{Math.round(invoice.confidence * 100)}%</Badge></div>
      <div className="mt-2.5 flex items-center justify-between border-t border-border/80 pt-2 text-[9px] text-muted-foreground"><span className="truncate">{invoice.filename}</span><span className="mono shrink-0 pl-2">{invoice.pageCount}p</span></div>
    </button>
  );
}
