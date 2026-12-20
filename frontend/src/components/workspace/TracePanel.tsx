"use client";

import { useState } from "react";
import { Check, Copy, Download, TerminalSquare } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { InvoiceRecord } from "@/types/invoice";

export function TracePanel({ invoice }: { invoice: InvoiceRecord }) {
  const [copied, setCopied] = useState(false);
  const payload = JSON.stringify({
    thread_id: invoice.id,
    status: invoice.status,
    extraction: {
      model: "qwen3.5:9b",
      confidence: invoice.confidence,
      fields: {
        invoice_number: invoice.invoiceNumber,
        vendor: invoice.vendor,
        issue_date: invoice.issueDate,
        due_date: invoice.dueDate,
        subtotal: invoice.subtotal,
        tax_amount: invoice.tax,
        total: invoice.total,
        currency: invoice.currency,
        line_items: invoice.lineItems,
      },
    },
    validation: invoice.validation,
    workflow: invoice.pipeline,
    events: invoice.trace,
  }, null, 2);

  const copy = async () => {
    await navigator.clipboard?.writeText(payload);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="custom-scrollbar h-full overflow-auto bg-[#0d0d10]">
      <header className="sticky top-0 z-10 flex items-center justify-between border-b border-border bg-[#0d0d10]/95 px-4 py-3 backdrop-blur sm:px-5"><div className="flex items-center gap-2"><TerminalSquare className="size-3.5 text-indigo-300" /><span className="text-xs font-semibold">Execution trace</span><Badge variant="outline" className="mono text-[8px]">JSON</Badge></div><div className="flex gap-1"><Button size="sm" variant="ghost" className="h-7 text-[10px]" onClick={() => void copy()}>{copied ? <Check /> : <Copy />}{copied ? "Copied" : "Copy JSON"}</Button><Button size="icon" variant="ghost" className="size-7" disabled aria-label="Download trace"><Download /></Button></div></header>
      <div className="p-4 sm:p-5">
        <div className="mb-4 rounded-md border border-border bg-black/20 p-3"><div className="flex items-center justify-between"><span className="mono text-[9px] text-muted-foreground">THREAD_ID</span><span className="mono text-[9px] text-indigo-300">{invoice.id}</span></div><div className="mt-2 flex items-center justify-between"><span className="mono text-[9px] text-muted-foreground">MODEL</span><span className="mono text-[9px] text-sky-300">qwen3.5:9b · temp 0.0</span></div><div className="mt-2 flex items-center justify-between"><span className="mono text-[9px] text-muted-foreground">RUN_STATUS</span><span className="mono text-[9px] text-emerald-300">{invoice.status.toUpperCase()}</span></div></div>
        <pre className="mono overflow-x-auto text-[9px] leading-[1.75] text-zinc-400">{payload.split("\n").map((line, index) => <code key={index} className="block"><span className="mr-4 inline-block w-5 select-none text-right text-zinc-700">{String(index + 1).padStart(2, "0")}</span><HighlightedJson line={line} /></code>)}</pre>
      </div>
    </div>
  );
}

function HighlightedJson({ line }: { line: string }) {
  const parts = line.split(/("[^"\\]*(?:\\.[^"\\]*)*"(?=\s*:)|"[^"\\]*(?:\\.[^"\\]*)*"|\b(?:true|false|null)\b|-?\d+(?:\.\d+)?)/g);
  return <>{parts.map((part, index) => {
    const color = part.startsWith('"') && /"\s*$/.test(part) ? "text-emerald-300" : part.startsWith('"') ? "text-sky-300" : /^(true|false|null)$/.test(part) ? "text-amber-300" : /^-?\d/.test(part) ? "text-violet-300" : "text-zinc-400";
    return <span key={index} className={color}>{part}</span>;
  })}</>;
}
