"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import {
  ArrowDownLeft,
  ArrowUpRight,
  Check,
  Command,
  FileUp,
  FileText,
  LoaderCircle,
  Moon,
  PanelRight,
  Plus,
  Search,
  ScanLine,
  Sun,
  UploadCloud,
  X,
} from "lucide-react";
import { useApp } from "@/components/app/app-context";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/workspace/StatusBadge";
import { cn } from "@/lib/utils";

export function TopCommandBar() {
  const router = useRouter();
  const { theme, setTheme } = useTheme();
  const { invoices, upload, copilotOpen, setCopilotOpen, setSelectedInvoiceId } = useApp();
  const [searchOpen, setSearchOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [notice, setNotice] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  const openSearch = useCallback(() => setSearchOpen(true), []);
  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openSearch();
      }
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, [openSearch]);

  const filtered = useMemo(() => {
    const value = query.toLowerCase().trim();
    return invoices.filter((invoice) => !value || [invoice.vendor, invoice.invoiceNumber, invoice.filename].some((field) => field.toLowerCase().includes(value))).slice(0, 6);
  }, [invoices, query]);

  const chooseInvoice = (id: string) => {
    setSelectedInvoiceId(id);
    setSearchOpen(false);
    setQuery("");
    router.push(`/invoices/${id}`);
  };

  const beginUpload = async () => {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setNotice("Choose a PDF file to continue.");
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      setNotice("PDF files must be 20 MB or smaller.");
      return;
    }
    setBusy(true);
    setNotice("");
    try {
      const invoice = await upload(file);
      setUploadOpen(false);
      setFile(null);
      router.push(`/invoices/${invoice.id}`);
      setNotice(`${invoice.filename} added to the processing queue`);
      window.setTimeout(() => setNotice(""), 3500);
    } catch {
      setNotice("Upload simulation failed. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <header className="sticky top-0 z-50 flex h-14 items-center justify-between border-b border-border bg-background/95 px-3 backdrop-blur-xl sm:px-5">
        <div className="flex min-w-0 items-center gap-5">
          <Link href="/" className="group flex shrink-0 items-center gap-2.5" aria-label="DocuFlow AI home">
            <span className="flex size-8 items-center justify-center rounded-lg border border-sky-400/20 bg-sky-400/10 text-sky-300 shadow-[0_0_22px_rgba(56,189,248,0.08)]"><ScanLine className="size-[17px]" /></span>
            <span className="text-[13px] font-semibold tracking-[-0.02em]">DocuFlow <span className="text-muted-foreground">AI</span></span>
            <span className="hidden rounded border border-border bg-secondary px-1.5 py-0.5 text-[9px] font-medium uppercase tracking-[0.12em] text-muted-foreground xl:inline">Ops</span>
          </Link>
          <div className="hidden h-5 w-px bg-border md:block" />
          <nav className="hidden items-center gap-1 md:flex">
            <Link href="/" className="rounded-md px-2.5 py-1.5 text-xs text-muted-foreground transition hover:bg-accent hover:text-foreground">Overview</Link>
            <Link href="/invoices" className="rounded-md px-2.5 py-1.5 text-xs text-muted-foreground transition hover:bg-accent hover:text-foreground">Invoices</Link>
          </nav>
        </div>
        <div className="flex items-center gap-1.5">
          <button onClick={openSearch} className="flex h-8 w-[clamp(120px,25vw,260px)] items-center gap-2 rounded-md border border-border bg-secondary/55 px-2.5 text-left text-xs text-muted-foreground transition hover:border-zinc-600 hover:bg-accent" aria-label="Search invoices">
            <Search className="size-3.5 shrink-0" /><span className="flex-1 truncate">Search anything...</span><kbd className="hidden items-center gap-0.5 rounded border border-border bg-background px-1.5 py-0.5 font-mono text-[9px] text-muted-foreground sm:flex"><Command className="size-2.5" /> K</kbd>
          </button>
          <Button size="sm" className="hidden h-8 bg-sky-400 px-2.5 text-[11px] font-semibold text-zinc-950 hover:bg-sky-300 sm:inline-flex" onClick={() => setUploadOpen(true)}><Plus className="size-3.5" /> Upload PDF</Button>
          <Button size="icon" variant="ghost" className="size-8 sm:hidden" aria-label="Upload PDF" onClick={() => setUploadOpen(true)}><FileUp className="size-4" /></Button>
          <span className="mx-0.5 hidden h-5 w-px bg-border sm:block" />
          <Button size="icon" variant="ghost" className="size-8" aria-label="Toggle theme" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
            <Sun className="light-icon size-4" /><Moon className="dark-icon hidden size-4 dark:block" />
          </Button>
          <Button size="icon" variant={copilotOpen ? "secondary" : "ghost"} className="size-8" aria-label="Toggle Co-Pilot drawer" onClick={() => setCopilotOpen(!copilotOpen)}><PanelRight className="size-4" /></Button>
          <span className="ml-1 hidden size-7 items-center justify-center rounded-full border border-border bg-gradient-to-br from-indigo-500/30 to-sky-500/20 text-[10px] font-semibold text-sky-100 sm:flex">NA</span>
        </div>
      </header>

      {notice && <div className="fixed right-4 top-[68px] z-[70] flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-card px-3 py-2.5 text-xs shadow-xl"><Check className="size-4 text-emerald-400" />{notice}<button onClick={() => setNotice("")} className="ml-2 text-muted-foreground"><X className="size-3.5" /></button></div>}

      <Dialog open={searchOpen} onOpenChange={setSearchOpen} title="Command search" description="Find an invoice or jump to a workspace. ⌘K to open, Esc to close." className="max-w-2xl">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input autoFocus value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search vendor, invoice ID, filename..." className="h-11 pl-10" />
        </div>
        <div className="mt-4 space-y-1">
          <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">Invoices</p>
          {filtered.length ? filtered.map((invoice) => (
            <button key={invoice.id} onClick={() => chooseInvoice(invoice.id)} className="flex w-full items-center gap-3 rounded-md px-2 py-2.5 text-left transition hover:bg-accent">
              <span className="flex size-8 items-center justify-center rounded-md border border-border bg-secondary"><FileText className="size-4 text-muted-foreground" /></span>
              <span className="min-w-0 flex-1"><span className="block truncate text-xs font-medium">{invoice.vendor}</span><span className="mono mt-0.5 block text-[10px] text-muted-foreground">{invoice.invoiceNumber} · {invoice.filename}</span></span>
              <StatusBadge status={invoice.status} />
              <ArrowUpRight className="size-3.5 text-muted-foreground" />
            </button>
          )) : <p className="px-2 py-8 text-center text-xs text-muted-foreground">No invoices found.</p>}
          <div className="mt-3 flex items-center justify-between border-t border-border px-2 pt-3 text-[10px] text-muted-foreground"><span>Navigate invoices</span><span className="mono flex items-center gap-1"><ArrowDownLeft className="size-3" /> Open</span></div>
        </div>
      </Dialog>

      <Dialog open={uploadOpen} onOpenChange={(open) => { setUploadOpen(open); if (!open) { setFile(null); setNotice(""); } }} title="Add invoice to queue" description="Upload a PDF to simulate ingestion, extraction, and validation.">
        <input ref={fileInput} type="file" accept="application/pdf,.pdf" className="hidden" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
        <button onClick={() => fileInput.current?.click()} onDragOver={(event) => { event.preventDefault(); setDragOver(true); }} onDragLeave={() => setDragOver(false)} onDrop={(event) => { event.preventDefault(); setDragOver(false); setFile(event.dataTransfer.files?.[0] ?? null); }} className={cn("flex min-h-44 w-full flex-col items-center justify-center rounded-lg border border-dashed px-5 text-center transition", dragOver ? "border-sky-400 bg-sky-400/10" : "border-border bg-background hover:border-zinc-500 hover:bg-accent")}>
          <span className="mb-3 flex size-11 items-center justify-center rounded-xl border border-sky-400/20 bg-sky-400/10 text-sky-300">{file ? <FileText className="size-5" /> : <UploadCloud className="size-5" />}</span>
          <span className="text-sm font-medium">{file?.name ?? "Drop a PDF here or browse files"}</span>
          <span className="mt-1 text-xs text-muted-foreground">PDF documents up to 20 MB</span>
        </button>
        {notice && <p className="mt-3 text-xs text-rose-400">{notice}</p>}
        <div className="mt-4 flex items-center justify-between">
          <p className="text-[10px] text-muted-foreground">Mock mode · no file leaves this browser</p>
          <div className="flex gap-2"><Button variant="ghost" size="sm" onClick={() => setUploadOpen(false)}>Cancel</Button><Button size="sm" disabled={!file || busy} onClick={beginUpload} className="bg-sky-400 text-zinc-950 hover:bg-sky-300">{busy ? <><LoaderCircle className="animate-spin" /> Adding...</> : "Add to queue"}</Button></div>
        </div>
      </Dialog>
    </>
  );
}
