"use client";

import { AlertTriangle, BadgeCheck, Braces, FileCheck2, ListChecks, PencilLine, ScanText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Tabs } from "@/components/ui/tabs";
import { ValidationPanel } from "@/components/workspace/ValidationPanel";
import { TracePanel } from "@/components/workspace/TracePanel";
import type { InvoiceRecord, ValidationFinding } from "@/types/invoice";

export type PanelTab = "extracted" | "validation" | "trace";

export function ExtractionPanel({ invoice, onChange, onEvidenceSelect, tab, onTabChange }: {
  invoice: InvoiceRecord;
  onChange: (changes: Partial<InvoiceRecord>) => void;
  onEvidenceSelect: (finding: ValidationFinding) => void;
  tab: PanelTab;
  onTabChange: (tab: PanelTab) => void;
}) {
  const failures = invoice.validation.findings.filter((finding) => finding.status === "fail").length;
  const reviews = invoice.validation.findings.filter((finding) => finding.status === "review").length;
  return (
    <section className="flex min-h-[600px] min-w-0 flex-col xl:min-h-0">
      <div className="flex h-11 shrink-0 items-center justify-between border-b border-border px-4">
        <Tabs value={tab} onChange={onTabChange} className="h-11 border-b-0" items={[
          { id: "extracted", label: "Extracted Data", icon: <ScanText className="size-3.5" /> },
          { id: "validation", label: "Validation & Evidence", icon: <ListChecks className="size-3.5" />, count: invoice.validation.findings.length },
          { id: "trace", label: "Raw Trace", icon: <Braces className="size-3.5" /> },
        ]} />
        <div className="hidden items-center gap-1.5 sm:flex"><span className="size-1.5 rounded-full bg-indigo-400" /><span className="mono text-[9px] text-muted-foreground">CONFIDENCE {Math.round(invoice.confidence * 100)}%</span></div>
      </div>
      {tab === "extracted" && <div className="custom-scrollbar min-h-0 flex-1 overflow-y-auto">
        <div className="flex items-start justify-between gap-3 border-b border-border px-4 py-4 sm:px-5">
          <div><div className="flex items-center gap-2"><h2 className="text-xs font-semibold">Invoice fields</h2><Badge variant="info" className="text-[8px]"><BadgeCheck className="size-3" />AI extracted</Badge></div><p className="mt-1 text-[10px] text-muted-foreground">Review and edit the structured values before approval.</p></div>
          <div className="flex items-center gap-1 text-[9px] text-muted-foreground"><PencilLine className="size-3" /> Editable</div>
        </div>
        {reviews > 0 && <div className="mx-4 mt-4 flex items-start gap-2 rounded-md border border-amber-500/20 bg-amber-500/[0.06] p-3 sm:mx-5"><AlertTriangle className="mt-0.5 size-3.5 shrink-0 text-amber-300" /><p className="text-[10px] leading-relaxed text-amber-100/80">{reviews} item{reviews > 1 ? "s" : ""} need a quick human check. The source value was not guessed where the document was ambiguous.</p></div>}
        <div className="grid grid-cols-2 gap-x-3 gap-y-3 px-4 py-4 sm:grid-cols-3 sm:px-5">
          <Field label="Vendor name" value={invoice.vendor} onChange={(value) => onChange({ vendor: value })} className="col-span-2 sm:col-span-1" />
          <Field label="Invoice number" value={invoice.invoiceNumber} onChange={(value) => onChange({ invoiceNumber: value })} mono />
          <Field label="Vendor tax ID" value={invoice.vendorTaxId} onChange={(value) => onChange({ vendorTaxId: value })} mono />
          <Field label="Issue date" value={invoice.issueDate} onChange={(value) => onChange({ issueDate: value })} type="date" />
          <Field label="Due date" value={invoice.dueDate} onChange={(value) => onChange({ dueDate: value })} type="date" />
          <Field label="Currency" value={invoice.currency} onChange={(value) => onChange({ currency: value.toUpperCase() })} mono />
        </div>
        <div className="border-y border-border bg-card/35 px-4 py-3 sm:px-5"><div className="flex items-center justify-between"><div><p className="text-[10px] font-semibold">Line items</p><p className="mono mt-0.5 text-[9px] text-muted-foreground">{invoice.lineItems.length} ROWS · AMOUNTS IN {invoice.currency}</p></div><Badge variant={failures ? "danger" : "success"} className="text-[8px]">{failures ? `${failures} mismatch${failures > 1 ? "es" : ""}` : "Math checked"}</Badge></div></div>
        <div className="custom-scrollbar overflow-x-auto">
          <table className="w-full min-w-[680px] border-collapse text-left">
            <thead><tr className="border-b border-border text-[8px] uppercase tracking-[0.1em] text-muted-foreground"><th className="px-4 py-2.5 font-medium sm:px-5">Description / SKU</th><th className="px-2 py-2.5 text-right font-medium">Qty</th><th className="px-2 py-2.5 text-right font-medium">Unit price</th><th className="px-2 py-2.5 text-right font-medium">Tax %</th><th className="px-2 py-2.5 text-right font-medium">Net</th><th className="px-4 py-2.5 text-right font-medium sm:px-5">Gross</th></tr></thead>
            <tbody>{invoice.lineItems.map((line, index) => <tr key={line.id} id={`line-${line.id}`} className="border-b border-border/70 align-middle hover:bg-accent/25">
              <td className="max-w-[210px] px-4 py-2.5 sm:px-5"><Input value={line.description} onChange={(event) => updateLine(index, { description: event.target.value })} className="h-7 border-transparent bg-transparent px-1.5 text-[10px] focus-visible:bg-background" /><Input value={line.sku} onChange={(event) => updateLine(index, { sku: event.target.value })} className="mono mt-0.5 h-5 border-transparent bg-transparent px-1.5 text-[8px] text-muted-foreground focus-visible:bg-background" /></td>
              <td className="px-2"><NumberInput ariaLabel="Quantity" value={line.quantity} onChange={(value) => updateLine(index, { quantity: value })} /></td>
              <td className="px-2"><NumberInput ariaLabel="Unit price" value={line.unitPrice} onChange={(value) => updateLine(index, { unitPrice: value })} /></td>
              <td className="px-2"><NumberInput ariaLabel="Tax rate" value={line.taxRate} onChange={(value) => updateLine(index, { taxRate: value })} suffix="%" /></td>
              <td className="px-2"><NumberInput ariaLabel="Net amount" value={line.netAmount} onChange={(value) => updateLine(index, { netAmount: value })} /></td>
              <td className="px-4 sm:px-5"><NumberInput ariaLabel="Gross amount" value={line.grossAmount} onChange={(value) => updateLine(index, { grossAmount: value })} /></td>
            </tr>)}</tbody>
          </table>
          {!invoice.lineItems.length && <div className="px-5 py-10 text-center text-xs text-muted-foreground">No line items were extracted.</div>}
        </div>
        <div className="grid grid-cols-1 gap-4 border-t border-border bg-card/25 px-4 py-4 sm:grid-cols-2 sm:px-5">
          <div className="flex items-start gap-2.5"><FileCheck2 className="mt-0.5 size-3.5 text-sky-300" /><div><p className="text-[10px] font-medium">Extraction confidence</p><div className="mt-2 flex items-center gap-2"><div className="h-1.5 w-28 overflow-hidden rounded-full bg-secondary"><div className={`h-full rounded-full ${invoice.confidence >= 0.9 ? "bg-emerald-400" : "bg-amber-400"}`} style={{ width: `${invoice.confidence * 100}%` }} /></div><span className="mono text-[9px]">{(invoice.confidence * 100).toFixed(1)}%</span></div></div></div>
          <div className="grid grid-cols-3 gap-2"><AmountField label="Subtotal" value={invoice.subtotal} onChange={(value) => onChange({ subtotal: value })} /><AmountField label="Tax" value={invoice.tax} onChange={(value) => onChange({ tax: value })} /><AmountField label="Total" value={invoice.total} onChange={(value) => onChange({ total: value })} total currency={invoice.currency} /></div>
        </div>
      </div>}
      {tab === "validation" && <div className="min-h-0 flex-1"><ValidationPanel invoice={invoice} onEvidenceSelect={onEvidenceSelect} /></div>}
      {tab === "trace" && <div className="min-h-0 flex-1"><TracePanel invoice={invoice} /></div>}
    </section>
  );

  function updateLine(index: number, changes: Partial<InvoiceRecord["lineItems"][number]>) {
    onChange({ lineItems: invoice.lineItems.map((line, rowIndex) => rowIndex === index ? { ...line, ...changes } : line) });
  }
}

function Field({ label, value, onChange, type = "text", mono = false, className = "" }: { label: string; value: string; onChange: (value: string) => void; type?: string; mono?: boolean; className?: string }) {
  return <label className={className}><span className="mb-1.5 block text-[9px] font-medium text-muted-foreground">{label}</span><Input type={type} value={value} onChange={(event) => onChange(event.target.value)} className={`h-8 text-[10px] ${mono ? "mono" : ""}`} /></label>;
}

function NumberInput({ value, onChange, ariaLabel, suffix }: { value: number | null; onChange: (value: number | null) => void; ariaLabel: string; suffix?: string }) {
  return <label className="relative block"><Input type="number" step="0.01" aria-label={ariaLabel} value={value ?? ""} onChange={(event) => onChange(event.target.value === "" ? null : Number(event.target.value))} className="mono h-7 min-w-[68px] border-transparent bg-transparent px-1 text-right text-[9px] focus-visible:bg-background" />{suffix && <span className="absolute right-1 top-1/2 -translate-y-1/2 text-[8px] text-muted-foreground">{suffix}</span>}</label>;
}

function AmountField({ label, value, onChange, total = false, currency = "EUR" }: { label: string; value: number | null; onChange: (value: number | null) => void; total?: boolean; currency?: string }) {
  return <label><span className="mb-1 block text-[8px] text-muted-foreground">{label}</span><Input type="number" step="0.01" value={value ?? ""} onChange={(event) => onChange(event.target.value === "" ? null : Number(event.target.value))} className={`mono h-8 px-2 text-[9px] ${total ? "border-sky-400/25 text-sky-200" : ""}`} aria-label={`${label} ${currency}`} /></label>;
}

