"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  CheckCheck,
  ChevronRight,
  CircleAlert,
  Clock3,
  FileCheck2,
  FileText,
  LoaderCircle,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { useApp } from "@/components/app/app-context";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/workspace/StatusBadge";
import { getDashboardStats } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/utils";
import type { DashboardStats, InvoiceRecord } from "@/types/invoice";

function StatCard({ title, value, detail, icon: Icon, accent, trend }: {
  title: string;
  value: string;
  detail: string;
  icon: typeof FileText;
  accent: string;
  trend?: string;
}) {
  return (
    <Card className="group relative overflow-hidden p-4 transition hover:border-zinc-600 sm:p-5">
      <div className={`absolute right-0 top-0 h-20 w-20 rounded-full opacity-[0.07] blur-2xl ${accent}`} />
      <div className="relative flex items-start justify-between">
        <div><p className="text-xs text-muted-foreground">{title}</p><p className="mono mt-3 text-[26px] font-medium tracking-tight">{value}</p></div>
        <span className={`flex size-9 items-center justify-center rounded-lg border border-border bg-background ${accent.replace("bg-", "text-")}`}><Icon className="size-[17px]" /></span>
      </div>
      <div className="relative mt-4 flex items-center justify-between text-[10px] text-muted-foreground">
        <span>{detail}</span>
        {trend && <span className="flex items-center gap-1 text-emerald-400"><ArrowUpRight className="size-3" />{trend}</span>}
      </div>
    </Card>
  );
}

export function OverviewDashboard() {
  const router = useRouter();
  const { invoices, upload } = useApp();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    getDashboardStats().then((result) => { if (active) setStats(result); });
    return () => { active = false; };
  }, [invoices]);

  const handleFile = async (file?: File) => {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) { setUploadError("Please choose a PDF file."); return; }
    if (file.size > 20 * 1024 * 1024) { setUploadError("PDF files must be 20 MB or smaller."); return; }
    setUploading(true);
    setUploadError("");
    try {
      const invoice = await upload(file);
      router.push(`/invoices/${invoice.id}`);
    } catch {
      setUploadError("Unable to add this file. Please try again.");
    } finally {
      setUploading(false);
    }
  };

  const recent = invoices.toSorted((a, b) => b.receivedAt.localeCompare(a.receivedAt)).slice(0, 5);

  return (
    <div className="subtle-grid min-h-[calc(100vh-56px)] px-4 py-7 sm:px-7 lg:px-10 lg:py-9">
      <div className="mx-auto max-w-[1440px]">
        <div className="mb-7 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
          <div>
            <div className="mb-3 flex items-center gap-2"><span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_10px_rgba(16,185,129,.7)]" /><span className="mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">Operations / Overview</span><Badge variant="info" className="ml-1 text-[9px]">Mock environment</Badge></div>
            <h1 className="text-2xl font-semibold tracking-[-0.04em] sm:text-[30px]">Good morning, Alex <span className="text-amber-300">✳</span></h1>
            <p className="mt-2 text-sm text-muted-foreground">Your invoice processing workspace is running smoothly.</p>
          </div>
          <div className="flex items-center gap-2">
            <div className="hidden rounded-lg border border-border bg-card/75 px-3 py-2 text-right sm:block"><p className="text-[9px] uppercase tracking-[0.14em] text-muted-foreground">Queue snapshot</p><p className="mono mt-0.5 text-sm">{stats?.pendingReview ?? "—"} <span className="font-sans text-[10px] text-muted-foreground">awaiting review</span></p></div>
            <Button onClick={() => router.push("/invoices")} variant="outline" className="h-10"><FileCheck2 className="text-sky-300" /> Open workspace <ArrowRight className="size-3.5" /></Button>
          </div>
        </div>

        <section aria-label="Invoice processing metrics" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard title="Total processed" value={stats ? String(stats.totalProcessed).padStart(2, "0") : "—"} detail="Invoices in current workspace" icon={FileText} accent="bg-sky-400" trend="12%" />
          <StatCard title="Auto-approved rate" value={stats ? `${Math.round(stats.autoApprovedRate * 100)}%` : "—"} detail="Validated without intervention" icon={ShieldCheck} accent="bg-emerald-400" trend="4.8%" />
          <StatCard title="Pending human review" value={stats ? String(stats.pendingReview).padStart(2, "0") : "—"} detail="Awaiting a reviewer decision" icon={Clock3} accent="bg-amber-400" />
          <StatCard title="Flagged discrepancies" value={stats ? String(stats.flaggedDiscrepancies).padStart(2, "0") : "—"} detail="Deterministic checks failed" icon={CircleAlert} accent="bg-rose-400" />
        </section>

        <section className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.65fr)_minmax(340px,0.9fr)]">
          <div className="space-y-5">
            <div className="flex items-center justify-between"><div><h2 className="text-sm font-semibold">Recent activity</h2><p className="mt-1 text-xs text-muted-foreground">Latest documents moving through the pipeline</p></div><button onClick={() => router.push("/invoices")} className="flex items-center gap-1 text-xs text-sky-300 hover:text-sky-200">View queue <ChevronRight className="size-3.5" /></button></div>
            <Card className="divide-y divide-border overflow-hidden">
              {recent.map((invoice, index) => <ActivityRow key={invoice.id} invoice={invoice} index={index} onClick={() => router.push(`/invoices/${invoice.id}`)} />)}
              {!recent.length && <div className="p-8 text-center text-sm text-muted-foreground">No invoices in the queue yet.</div>}
            </Card>
          </div>

          <div className="space-y-5">
            <div><h2 className="text-sm font-semibold">Add documents</h2><p className="mt-1 text-xs text-muted-foreground">Start a new invoice processing run</p></div>
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              onDragOver={(event) => { event.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(event) => { event.preventDefault(); setDragOver(false); void handleFile(event.dataTransfer.files?.[0]); }}
              className={`group flex min-h-[225px] w-full flex-col items-center justify-center rounded-xl border border-dashed px-5 text-center transition ${dragOver ? "border-sky-400 bg-sky-400/10" : "border-zinc-700 bg-card/70 hover:border-zinc-500 hover:bg-card"}`}
            >
              <input ref={inputRef} type="file" accept="application/pdf,.pdf" className="hidden" onChange={(event) => { void handleFile(event.target.files?.[0]); event.target.value = ""; }} />
              <span className="mb-4 flex size-12 items-center justify-center rounded-xl border border-sky-400/20 bg-sky-400/10 text-sky-300 transition group-hover:scale-105"><UploadCloud className="size-5" /></span>
              <span className="text-sm font-medium">Drop your invoice here</span>
              <span className="mt-1.5 text-xs text-muted-foreground">or <span className="text-sky-300 underline underline-offset-2">browse files</span> to upload</span>
              <span className="mono mt-4 rounded border border-border bg-background px-2 py-1 text-[9px] text-muted-foreground">PDF · MAX 20 MB</span>
            </button>
            {uploadError && <p className="-mt-3 text-xs text-rose-400">{uploadError}</p>}
            {uploading && <div className="flex items-center gap-2 text-xs text-sky-300"><LoaderCircle className="size-3.5 animate-spin" /> Adding document to queue…</div>}
            <Card className="flex items-start gap-3 p-4"><span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-300"><Sparkles className="size-4" /></span><div><p className="text-xs font-medium">AI extraction is ready</p><p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">Structured extraction, deterministic checks, and confidence signals are simulated for this workspace.</p></div></Card>
          </div>
        </section>

        <footer className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-[10px] text-muted-foreground"><span className="flex items-center gap-2"><span className="size-1.5 rounded-full bg-emerald-400" /> All systems operational <span className="text-zinc-700">/</span> Mock API connected</span><span className="mono">Last sync 09:41:06 UTC</span></footer>
      </div>
    </div>
  );
}

function ActivityRow({ invoice, index, onClick }: { invoice: InvoiceRecord; index: number; onClick: () => void }) {
  const Icons = [FileText, CheckCheck, ArrowDownRight, FileCheck2, CircleAlert];
  const Icon = Icons[index % Icons.length];
  return (
    <button onClick={onClick} className="flex w-full items-center gap-3 p-4 text-left transition hover:bg-accent/60 sm:px-5">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-background text-muted-foreground"><Icon className="size-4" /></span>
      <span className="min-w-0 flex-1"><span className="flex flex-wrap items-center gap-2"><span className="truncate text-xs font-medium">{invoice.vendor}</span><StatusBadge status={invoice.status} /></span><span className="mono mt-1 block truncate text-[10px] text-muted-foreground">{invoice.invoiceNumber} <span className="text-zinc-600">·</span> {invoice.filename}</span></span>
      <span className="hidden text-right sm:block"><span className="mono block text-xs">{formatMoney(invoice.total, invoice.currency)}</span><span className="mt-1 block text-[10px] text-muted-foreground">{formatDate(invoice.issueDate)}</span></span>
      <ChevronRight className="size-4 shrink-0 text-muted-foreground" />
    </button>
  );
}
