"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowUp,
  Bot,
  Check,
  ChevronDown,
  FileSearch,
  ListTree,
  Paperclip,
  PanelRightClose,
  Sparkles,
  UserRound,
} from "lucide-react";
import { useApp } from "@/components/app/app-context";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { Citation, InvoiceRecord } from "@/types/invoice";

interface ChatMessage {
  id: string;
  role: "assistant" | "user";
  text: string;
  citations?: Citation[];
}

const suggestions = ["Summarize validation issues", "Check line item math", "What needs my attention?"];

export function CoPilotDrawer({ invoice, onClose, onCitation }: {
  invoice: InvoiceRecord | null;
  onClose?: () => void;
  onCitation?: (citation: Citation) => void;
}) {
  const { ask, invoices } = useApp();
  const [allInvoices, setAllInvoices] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    { id: "welcome", role: "assistant", text: invoice ? `I’m looking at ${invoice.invoiceNumber} from ${invoice.vendor}. Ask me to explain a finding or compare the extracted values with their source evidence.` : "I can help you review the current invoice queue. Ask about a discrepancy, validation rule, or what to review next." },
  ]);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);

  const submit = async (event?: FormEvent, prompt = input) => {
    event?.preventDefault();
    const question = prompt.trim();
    if (!question || busy) return;
    setInput("");
    setMessages((current) => [...current, { id: `user-${Date.now()}`, role: "user", text: question }]);
    setBusy(true);
    try {
      const reply = await ask(question, allInvoices);
      setMessages((current) => [...current, { id: `assistant-${Date.now()}`, role: "assistant", text: reply.text, citations: reply.citations }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <aside className="flex h-full min-h-0 flex-col bg-card">
      <header className="flex h-[54px] shrink-0 items-center justify-between border-b border-border px-4">
        <div className="flex items-center gap-2.5"><span className="relative flex size-7 items-center justify-center rounded-lg border border-indigo-400/20 bg-gradient-to-br from-indigo-500/15 to-sky-400/10 text-indigo-200"><Sparkles className="size-3.5" /><span className="absolute -bottom-0.5 -right-0.5 size-2 rounded-full border border-card bg-emerald-400" /></span><div><p className="text-[11px] font-semibold">DocuFlow Co-Pilot</p><p className="mono text-[8px] text-muted-foreground">GROUNDED ASSISTANT</p></div></div>
        <div className="flex items-center gap-1">{onClose && <Button size="icon" variant="ghost" className="size-7" onClick={onClose} aria-label="Close Co-Pilot"><PanelRightClose /></Button>}<Button size="icon" variant="ghost" className="size-7" aria-label="More Co-Pilot options"><ChevronDown /></Button></div>
      </header>
      <div className="border-b border-border px-3 py-3">
        <button onClick={() => setAllInvoices(!allInvoices)} className="flex w-full items-center justify-between rounded-md border border-border bg-background px-2.5 py-2 text-left transition hover:bg-accent"><span className="flex min-w-0 items-center gap-2"><span className="flex size-6 items-center justify-center rounded bg-indigo-500/10 text-indigo-300"><ListTree className="size-3.5" /></span><span className="min-w-0"><span className="block text-[9px] font-medium">{allInvoices ? "All invoices" : invoice?.invoiceNumber ?? "Current workspace"}</span><span className="mt-0.5 block truncate text-[8px] text-muted-foreground">{allInvoices ? `${invoices.length} documents in queue` : invoice?.vendor ?? "Choose an invoice to focus context"}</span></span></span><ChevronDown className={`size-3.5 text-muted-foreground transition ${allInvoices ? "rotate-180" : ""}`} /></button>
        <div className="mt-2 flex items-center gap-1.5 text-[8px] text-muted-foreground"><span className="size-1.5 rounded-full bg-indigo-400" />Answers cite extracted fields and validation evidence</div>
      </div>
      <div ref={scrollRef} className="custom-scrollbar min-h-0 flex-1 space-y-4 overflow-y-auto p-3">
        <div className="mx-auto flex max-w-[230px] items-center justify-center gap-2 rounded-full border border-border/70 bg-background/60 px-3 py-1.5 text-[8px] text-muted-foreground"><span className="size-1.5 rounded-full bg-emerald-400" /> Context ready <span className="text-zinc-700">·</span> {allInvoices ? "Queue" : "Invoice"}</div>
        {messages.map((message) => <Message key={message.id} message={message} onCitation={onCitation} />)}
        {busy && <div className="flex items-start gap-2.5"><span className="flex size-6 shrink-0 items-center justify-center rounded-md bg-indigo-500/10 text-indigo-300"><Bot className="size-3.5" /></span><span className="rounded-lg border border-border bg-background px-3 py-2.5"><span className="flex items-center gap-1"><span className="size-1 rounded-full bg-indigo-300 animate-pulse" /><span className="size-1 rounded-full bg-indigo-300 animate-pulse [animation-delay:150ms]" /><span className="size-1 rounded-full bg-indigo-300 animate-pulse [animation-delay:300ms]" /><span className="ml-1 text-[9px] text-muted-foreground">Thinking from invoice context</span></span></span></div>}
      </div>
      <div className="shrink-0 border-t border-border p-3">
        {messages.length === 1 && <div className="mb-2 flex flex-wrap gap-1.5">{suggestions.map((suggestion) => <button key={suggestion} onClick={() => void submit(undefined, suggestion)} className="rounded-full border border-border bg-background px-2.5 py-1.5 text-[8px] text-muted-foreground transition hover:border-indigo-400/30 hover:text-indigo-200">{suggestion}</button>)}</div>}
        <form onSubmit={(event) => void submit(event)} className="rounded-lg border border-border bg-background p-2 focus-within:border-indigo-400/30">
          <Input value={input} onChange={(event) => setInput(event.target.value)} placeholder="Ask about this invoice..." className="h-8 border-0 bg-transparent px-1 text-[10px] shadow-none focus-visible:ring-0" />
          <div className="mt-1 flex items-center justify-between"><button type="button" className="flex items-center gap-1 rounded px-1.5 py-1 text-[8px] text-muted-foreground hover:bg-accent"><Paperclip className="size-3" /> Add context</button><div className="flex items-center gap-2"><span className="mono text-[8px] text-muted-foreground">⌘ ↵</span><Button size="icon" className="size-7 bg-indigo-500 text-white hover:bg-indigo-400" disabled={!input.trim() || busy} aria-label="Send message"><ArrowUp className="size-3.5" /></Button></div></div>
        </form>
        <p className="mt-2 text-center text-[8px] text-muted-foreground/70">AI responses are mock and grounded in visible sample data.</p>
      </div>
    </aside>
  );
}

function Message({ message, onCitation }: { message: ChatMessage; onCitation?: (citation: Citation) => void }) {
  const user = message.role === "user";
  return <div className={cn("flex items-start gap-2.5", user && "flex-row-reverse")}>
    <span className={cn("flex size-6 shrink-0 items-center justify-center rounded-md", user ? "bg-secondary text-muted-foreground" : "bg-indigo-500/10 text-indigo-300")}>{user ? <UserRound className="size-3.5" /> : <Bot className="size-3.5" />}</span>
    <div className={cn("min-w-0 max-w-[88%] rounded-lg border px-3 py-2.5", user ? "border-sky-400/15 bg-sky-400/[0.055]" : "border-border bg-background")}>
      {!user && <p className="mb-1.5 flex items-center gap-1 text-[8px] font-semibold uppercase tracking-[0.1em] text-indigo-300"><Sparkles className="size-2.5" />Co-Pilot</p>}
      <p className="whitespace-pre-line text-[10px] leading-[1.7] text-foreground/90">{message.text}</p>
      {!!message.citations?.length && <div className="mt-2 flex flex-wrap gap-1.5 border-t border-border/70 pt-2">{message.citations.map((citation) => <button key={`${citation.type}-${citation.id}`} onClick={() => onCitation?.(citation)} className="inline-flex items-center gap-1 rounded border border-indigo-400/20 bg-indigo-400/[0.06] px-1.5 py-1 text-[8px] text-indigo-200 transition hover:bg-indigo-400/15"><FileSearch className="size-2.5" />{citation.label}<ArrowUp className="size-2 -rotate-45" /></button>)}</div>}
      <div className="mt-2 flex items-center gap-1 text-[7px] text-muted-foreground"><Check className="size-2.5 text-emerald-400" />Referenced local invoice fields</div>
    </div>
  </div>;
}
