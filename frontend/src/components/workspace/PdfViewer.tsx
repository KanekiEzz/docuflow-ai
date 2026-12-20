"use client";

import { useState } from "react";
import { ChevronLeft, ChevronRight, Download, FileText, Minus, Plus, ScanEye } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { InvoiceRecord } from "@/types/invoice";
import { formatDate, formatMoney } from "@/lib/utils";

export function PdfViewer({ invoice, highlight, focusPage }: { invoice: InvoiceRecord; highlight?: string | null; focusPage?: number | null }) {
  const [pageState, setPageState] = useState<{ focusPage: number | null | undefined; page: number }>({ focusPage: undefined, page: 1 });
  const [zoom, setZoom] = useState(100);
  const page = pageState.focusPage === focusPage
    ? Math.min(invoice.pageCount, Math.max(1, pageState.page))
    : focusPage
      ? Math.min(invoice.pageCount, Math.max(1, focusPage))
      : 1;
  const changePage = (nextPage: number) => setPageState({ focusPage, page: Math.min(invoice.pageCount, Math.max(1, nextPage)) });
  const lines = invoice.lineItems;
  return (
    <section className="flex min-h-[560px] flex-col border-b border-border xl:min-h-0 xl:border-b-0 xl:border-r">
      <header className="flex h-11 shrink-0 items-center justify-between border-b border-border px-3">
        <div className="flex min-w-0 items-center gap-2"><FileText className="size-3.5 text-rose-300" /><span className="truncate text-[10px] font-medium">{invoice.filename}</span><Badge variant="outline" className="hidden text-[8px] md:inline-flex">PDF</Badge></div>
        <div className="flex items-center gap-1">
          <span className="mono mr-1 text-[9px] text-muted-foreground">{page} / {invoice.pageCount}</span>
          <Button variant="ghost" size="icon" className="size-7" disabled={page <= 1} onClick={() => changePage(page - 1)} aria-label="Previous page"><ChevronLeft /></Button>
          <Button variant="ghost" size="icon" className="size-7" disabled={page >= invoice.pageCount} onClick={() => changePage(page + 1)} aria-label="Next page"><ChevronRight /></Button>
          <span className="mx-1 h-4 w-px bg-border" />
          <Button variant="ghost" size="icon" className="size-7" onClick={() => setZoom((current) => Math.max(70, current - 10))} aria-label="Zoom out"><Minus /></Button>
          <span className="mono w-8 text-center text-[9px] text-muted-foreground">{zoom}%</span>
          <Button variant="ghost" size="icon" className="size-7" onClick={() => setZoom((current) => Math.min(130, current + 10))} aria-label="Zoom in"><Plus /></Button>
          <Button variant="ghost" size="icon" className="hidden size-7 sm:inline-flex" aria-label="Preview mode"><ScanEye /></Button>
        </div>
      </header>
      <div className="custom-scrollbar subtle-grid min-h-0 flex-1 overflow-auto p-4 sm:p-7">
        <div className="pdf-paper mx-auto min-h-[700px] w-full max-w-[560px] origin-top bg-[#fffefb] px-8 py-9 text-zinc-800 sm:px-12 sm:py-12" style={{ transform: `scale(${zoom / 100})`, marginBottom: `${zoom - 100}px` }}>
          <div className="flex items-start justify-between border-b border-zinc-200 pb-7">
            <div><div className="mb-2 flex items-center gap-2"><span className="flex size-7 items-center justify-center rounded bg-zinc-900 text-white"><FileText className="size-3.5" /></span><span className="text-[10px] font-bold uppercase tracking-[0.18em]">{invoice.vendor}</span></div><p className="max-w-52 text-[9px] leading-relaxed text-zinc-500">{invoice.vendorAddress || "Business address not extracted"}</p><p className="mt-1 text-[9px] text-zinc-500">Tax ID: {invoice.vendorTaxId || "—"}</p></div>
            <div className="text-right"><p className="text-[24px] font-light tracking-[0.12em] text-zinc-700">INVOICE</p><p className="mt-1 font-mono text-[9px] text-zinc-500">{invoice.invoiceNumber}</p></div>
          </div>
          <div className="grid grid-cols-2 gap-5 py-6">
            <div><p className="mb-1.5 text-[8px] font-bold uppercase tracking-[0.12em] text-zinc-400">Bill to</p><p className="text-[10px] font-semibold">{invoice.customer}</p><p className="mt-1 text-[9px] text-zinc-500">Accounts Payable</p></div>
            <div className="grid grid-cols-2 gap-y-3 text-[9px]"><span className="text-zinc-400">Invoice date</span><span className="text-right font-mono">{formatDate(invoice.issueDate)}</span><span className="text-zinc-400">Due date</span><span className="text-right font-mono">{formatDate(invoice.dueDate)}</span><span className="text-zinc-400">Currency</span><span className="text-right font-mono">{invoice.currency}</span></div>
          </div>
          <table className="w-full border-collapse text-left text-[9px]">
            <thead><tr className="border-y border-zinc-300 text-[8px] uppercase tracking-[0.1em] text-zinc-500"><th className="py-2.5 font-semibold">Description</th><th className="py-2.5 text-right font-semibold">Qty</th><th className="py-2.5 text-right font-semibold">Unit price</th><th className="py-2.5 text-right font-semibold">Net</th></tr></thead>
            <tbody>{lines.map((line) => <tr key={line.id} id={`document-${line.id}`} className={`border-b border-zinc-200 align-top ${highlight === line.id ? "bg-sky-100" : ""}`}><td className="py-3 pr-3"><p className="font-medium">{line.description}</p><p className="mt-1 font-mono text-[8px] text-zinc-400">{line.sku}</p></td><td className="mono py-3 text-right">{line.quantity ?? "—"}</td><td className="mono py-3 text-right">{line.unitPrice === null ? "—" : formatMoney(line.unitPrice, invoice.currency)}</td><td className="mono py-3 text-right">{line.netAmount === null ? "—" : formatMoney(line.netAmount, invoice.currency)}</td></tr>)}</tbody>
          </table>
          <div className="ml-auto mt-6 w-48 space-y-2 text-[9px]"><div className="flex justify-between"><span className="text-zinc-500">Subtotal</span><span className="mono">{formatMoney(invoice.subtotal, invoice.currency)}</span></div><div className="flex justify-between"><span className="text-zinc-500">Tax</span><span className="mono">{formatMoney(invoice.tax, invoice.currency)}</span></div><div className={`flex justify-between border-t border-zinc-300 pt-2 font-bold ${highlight === "total" ? "rounded bg-sky-100 px-1" : ""}`}><span>Total due</span><span className="mono">{formatMoney(invoice.total, invoice.currency)}</span></div></div>
          <div className="mt-10 flex items-center justify-between border-t border-zinc-200 pt-4 text-[8px] text-zinc-400"><span>Payment terms: Net 30 days</span><span>Page {page} of {invoice.pageCount}</span></div>
          <div className="mt-9 rounded border border-dashed border-zinc-200 bg-zinc-50 p-3 text-[8px] leading-relaxed text-zinc-400"><span className="font-semibold uppercase tracking-wider">Preview sample</span><br />This rendered invoice is a local visual fallback for mocked documents. No source PDF is loaded or transmitted.</div>
        </div>
      </div>
      <footer className="flex h-8 shrink-0 items-center justify-between border-t border-border px-3 text-[9px] text-muted-foreground"><span>Local preview fallback</span><span className="flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-emerald-400" /> Document parsed</span><Button variant="ghost" size="sm" className="h-6 px-1.5 text-[9px]" disabled><Download className="size-3" /> Export</Button></footer>
    </section>
  );
}
