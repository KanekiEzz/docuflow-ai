"use client";

import { useState } from "react";
import { ArrowUpRight, Check, ChevronDown, CircleAlert, CircleHelp, Copy, Info, ShieldCheck, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatMoney } from "@/lib/utils";
import type { InvoiceRecord, ValidationFinding } from "@/types/invoice";

export function ValidationPanel({ invoice, onEvidenceSelect }: { invoice: InvoiceRecord; onEvidenceSelect: (finding: ValidationFinding) => void }) {
  const [copied, setCopied] = useState(false);
  const failed = invoice.validation.findings.filter((finding) => finding.status === "fail").length;
  const review = invoice.validation.findings.filter((finding) => finding.status === "review").length;
  const passed = invoice.validation.findings.filter((finding) => finding.status === "pass").length;
  const copyRunId = async () => {
    await navigator.clipboard?.writeText(invoice.validation.id);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1400);
  };

  return (
    <div className="custom-scrollbar h-full overflow-y-auto">
      <div className="sticky top-0 z-10 border-b border-border bg-card/95 px-4 py-3 backdrop-blur sm:px-5">
        <div className="flex items-center justify-between"><div><p className="text-xs font-semibold">Deterministic validation</p><p className="mono mt-1 text-[9px] text-muted-foreground">RUN {invoice.validation.id}</p></div><Button variant="ghost" size="sm" className="h-7 text-[10px]" onClick={() => void copyRunId()}><Copy className="size-3" />{copied ? "Copied" : "Copy run ID"}</Button></div>
        <div className="mt-3 flex flex-wrap items-center gap-2"><Badge variant="success"><Check className="size-3" />{passed} Passed</Badge>{review > 0 && <Badge variant="warning"><CircleHelp className="size-3" />{review} Review</Badge>}{failed > 0 && <Badge variant="danger"><CircleAlert className="size-3" />{failed} Failed</Badge>}<span className="mono ml-auto text-[9px] text-muted-foreground">Tolerance ±{formatMoney(invoice.validation.tolerance, invoice.currency)}</span></div>
      </div>
      <div className="space-y-2.5 p-3 sm:p-4">
        {invoice.validation.findings.length ? invoice.validation.findings.map((finding) => <FindingCard key={finding.id} finding={finding} currency={invoice.currency} onEvidence={() => onEvidenceSelect(finding)} />) : <Card className="flex flex-col items-center p-8 text-center"><ShieldCheck className="mb-3 size-6 text-emerald-400" /><p className="text-xs font-medium">No validation findings</p><p className="mt-1 text-[10px] text-muted-foreground">Rules will appear here after processing completes.</p></Card>}
        <Card className="p-4"><div className="flex items-start gap-2.5"><Info className="mt-0.5 size-3.5 shrink-0 text-sky-300" /><div><p className="text-[10px] font-semibold">Calculation policy</p><p className="mt-1 text-[10px] leading-relaxed text-muted-foreground">Amounts use Decimal precision with half-up rounding at line level. The invoice values shown here are preserved from extraction; computed values are used only for comparison.</p></div></div></Card>
      </div>
    </div>
  );
}

function FindingCard({ finding, currency, onEvidence }: { finding: ValidationFinding; currency: string; onEvidence: () => void }) {
  const [expanded, setExpanded] = useState(finding.status !== "pass");
  const Icon = finding.status === "pass" ? Check : finding.status === "fail" ? X : CircleHelp;
  const border = finding.status === "pass" ? "border-emerald-500/15" : finding.status === "fail" ? "border-rose-500/25" : "border-amber-500/20";
  const tone = finding.status === "pass" ? "text-emerald-400 bg-emerald-400/10" : finding.status === "fail" ? "text-rose-400 bg-rose-400/10" : "text-amber-300 bg-amber-400/10";
  return (
    <Card className={`overflow-hidden ${border}`}>
      <button onClick={() => setExpanded(!expanded)} className="flex w-full items-start gap-3 p-3.5 text-left">
        <span className={`mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full ${tone}`}><Icon className="size-3.5" /></span>
        <span className="min-w-0 flex-1"><span className="flex flex-wrap items-center gap-2"><span className="text-[11px] font-semibold">{finding.title}</span><span className="mono rounded bg-secondary px-1.5 py-0.5 text-[8px] text-muted-foreground">{finding.ruleId}</span></span><span className="mt-1 block text-[10px] leading-relaxed text-muted-foreground">{finding.message}</span></span>
        {finding.expected !== undefined && finding.actual !== undefined && <span className="hidden text-right sm:block"><span className="mono block text-[9px] text-muted-foreground">Exp. {formatMoney(finding.expected, currency)}</span><span className={`mono mt-1 block text-[9px] ${finding.status === "fail" ? "text-rose-300" : "text-foreground"}`}>Act. {formatMoney(finding.actual, currency)}</span></span>}
        <ChevronDown className={`mt-1 size-3.5 shrink-0 text-muted-foreground transition ${expanded ? "rotate-180" : ""}`} />
      </button>
      {expanded && <div className="border-t border-border/80 px-3.5 py-3 pl-[52px]">
        {finding.field && <p className="mono mb-2 text-[9px] text-muted-foreground">FIELD <span className="text-sky-300">{finding.field}</span></p>}
        {finding.evidence.length ? <div className="space-y-2">{finding.evidence.map((evidence, index) => <button key={`${evidence.page}-${index}`} onClick={onEvidence} className="group block w-full rounded-md border border-border/70 bg-background/60 p-2.5 text-left transition hover:border-sky-400/30 hover:bg-sky-400/[0.035]"><span className="flex items-center justify-between text-[8px] font-semibold uppercase tracking-[0.1em] text-muted-foreground"><span>Source evidence · page {evidence.page}</span><ArrowUpRight className="size-3 opacity-0 transition group-hover:opacity-100" /></span><span className="mt-1.5 block text-[10px] leading-relaxed text-foreground/85">“{evidence.snippet}”</span>{evidence.value && <span className="mono mt-1.5 block text-[9px] text-sky-300">Extracted: {evidence.value}</span>}</button>)}</div> : <p className="text-[10px] text-muted-foreground">No source snippet was attached to this finding.</p>}
      </div>}
    </Card>
  );
}
