import { mockInvoices } from "@/lib/mock-data";
import { formatMoney } from "@/lib/utils";
import type {
  CopilotReply,
  DashboardStats,
  InvoiceRecord,
  InvoiceStatus,
} from "@/types/invoice";

// Swap these mocked implementations for fetch calls when the backend API is exposed.
// Keeping the base URL here prevents UI components from coupling to transport details.
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "";

const invoiceStore = structuredClone(mockInvoices);

const latency = (milliseconds = 320) =>
  new Promise<void>((resolve) => window.setTimeout(resolve, milliseconds));

const copy = <T,>(value: T): T => structuredClone(value);

function getStoredInvoice(id: string) {
  return invoiceStore.find((invoice) => invoice.id === id);
}

export async function listInvoices(): Promise<InvoiceRecord[]> {
  await latency(260);
  return copy(invoiceStore.toSorted((a, b) => b.receivedAt.localeCompare(a.receivedAt)));
}

export async function getInvoice(id: string): Promise<InvoiceRecord | null> {
  await latency(180);
  const invoice = getStoredInvoice(id);
  return invoice ? copy(invoice) : null;
}

export async function getDashboardStats(): Promise<DashboardStats> {
  await latency(240);
  const completed = invoiceStore.filter((invoice) => invoice.status !== "processing");
  const approved = completed.filter((invoice) => invoice.status === "approved");
  return {
    totalProcessed: completed.length,
    autoApprovedRate: completed.length ? approved.length / completed.length : 0,
    pendingReview: invoiceStore.filter((invoice) => invoice.status === "needs_review").length,
    flaggedDiscrepancies: invoiceStore.filter((invoice) => invoice.status === "discrepancy").length,
  };
}

export async function updateInvoice(
  id: string,
  changes: Partial<Pick<InvoiceRecord, "vendor" | "vendorTaxId" | "invoiceNumber" | "issueDate" | "dueDate" | "currency" | "subtotal" | "tax" | "total" | "lineItems">>,
): Promise<InvoiceRecord> {
  await latency(340);
  const invoice = getStoredInvoice(id);
  if (!invoice) throw new Error("Invoice not found.");
  Object.assign(invoice, copy(changes));
  invoice.trace.unshift({
    timestamp: new Date().toLocaleTimeString("en-GB", { hour12: false }),
    level: "info",
    message: "Reviewer edits saved to the local mock session.",
    node: "human_review",
  });
  return copy(invoice);
}

async function setReviewStatus(id: string, status: InvoiceStatus): Promise<InvoiceRecord> {
  await latency(420);
  const invoice = getStoredInvoice(id);
  if (!invoice) throw new Error("Invoice not found.");
  invoice.status = status;
  invoice.pipeline = invoice.pipeline.map((step) =>
    step.id === "human_review"
      ? { ...step, status: status === "approved" ? "complete" : "failed", detail: status === "approved" ? "Approved by you" : "Rejected by you" }
      : step,
  );
  invoice.trace.unshift({
    timestamp: new Date().toLocaleTimeString("en-GB", { hour12: false }),
    level: status === "approved" ? "success" : "warning",
    message: status === "approved" ? "Invoice approved by reviewer." : "Invoice rejected by reviewer.",
    node: "human_review",
  });
  return copy(invoice);
}

export const approveInvoice = (id: string) => setReviewStatus(id, "approved");
export const rejectInvoice = (id: string) => setReviewStatus(id, "discrepancy");

function uploadedInvoice(file: File): InvoiceRecord {
  const id = `upload-${Date.now().toString(36)}`;
  const receivedAt = new Date().toISOString();
  return {
    id,
    invoiceNumber: "EXTRACTING…",
    vendor: file.name.replace(/\.pdf$/i, "").replace(/[_-]/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase()),
    vendorTaxId: "",
    vendorAddress: "",
    customer: "Northstar Analytics SAS",
    issueDate: "",
    dueDate: "",
    currency: "EUR",
    subtotal: null,
    tax: null,
    total: null,
    confidence: 0,
    status: "processing",
    filename: file.name,
    pageCount: 1,
    receivedAt,
    lineItems: [],
    validation: { id: `val-${id}`, status: "needs_review", tolerance: 0.01, completedAt: receivedAt, findings: [] },
    pipeline: [
      { id: "ingestion", label: "Ingestion & OCR", status: "active", detail: "Reading PDF pages…" },
      { id: "extraction", label: "LLM extraction", status: "waiting", detail: "Queued" },
      { id: "validation", label: "Rules validation", status: "waiting", detail: "Queued" },
      { id: "human_review", label: "Human review", status: "waiting", detail: "Queued" },
    ],
    trace: [{ timestamp: new Date().toLocaleTimeString("en-GB", { hour12: false }), level: "info", message: `Upload received · ${file.name}`, node: "ingest_pdf" }],
  };
}

export async function uploadInvoice(file: File): Promise<InvoiceRecord> {
  await latency(480);
  const invoice = uploadedInvoice(file);
  invoiceStore.unshift(invoice);

  // Simulate the async pipeline advancing to a reviewable extraction result.
  window.setTimeout(() => {
    const current = getStoredInvoice(invoice.id);
    if (!current) return;
    current.invoiceNumber = `DF-${new Date().getFullYear()}-${String(invoiceStore.length).padStart(4, "0")}`;
    current.status = "needs_review";
    current.confidence = 0.91;
    current.subtotal = 2480;
    current.tax = 496;
    current.total = 2976;
    current.issueDate = new Date().toISOString().slice(0, 10);
    current.dueDate = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10);
    current.lineItems = [{ id: `li-${invoice.id}`, description: "Extracted invoice services", sku: "SVC-EXTRACTED", quantity: 4, unitPrice: 620, taxRate: 20, netAmount: 2480, grossAmount: 2976 }];
    current.validation = {
      id: `val-${invoice.id}`,
      status: "needs_review",
      tolerance: 0.01,
      completedAt: new Date().toISOString(),
      findings: [{
        id: `finding-${invoice.id}`,
        ruleId: "DOC-REVIEW-001",
        title: "New document ready for review",
        message: "Mock extraction completed. Confirm the extracted header fields and amounts.",
        severity: "warning",
        status: "review",
        evidence: [{ page: 1, field: "total", snippet: "Total due EUR 2,976.00", value: "2,976.00" }],
      }],
    };
    current.pipeline = [
      { id: "ingestion", label: "Ingestion & OCR", status: "complete", durationMs: 640, detail: "PDF pages parsed" },
      { id: "extraction", label: "LLM extraction", status: "complete", durationMs: 1820, detail: "Structured invoice fields extracted", confidence: 0.91 },
      { id: "validation", label: "Rules validation", status: "complete", durationMs: 12, detail: "6 checks passed · review recommended" },
      { id: "human_review", label: "Human review", status: "waiting", detail: "Awaiting reviewer decision" },
    ];
    current.trace.unshift({ timestamp: new Date().toLocaleTimeString("en-GB", { hour12: false }), level: "success", message: "Mock extraction and deterministic checks completed.", node: "process_invoice" });
  }, 3400);

  return copy(invoice);
}

export async function askCopilot(
  prompt: string,
  invoice: InvoiceRecord | null,
  allInvoices = false,
): Promise<CopilotReply> {
  await latency(860);
  if (!invoice || allInvoices) {
    return {
      text: `Across the current queue, ${invoiceStore.filter((item) => item.status === "needs_review").length} invoices need review and ${invoiceStore.filter((item) => item.status === "discrepancy").length} have discrepancies. Start with the lowest-confidence review item, then inspect its source evidence before approving.`,
      citations: invoiceStore.filter((item) => item.status === "needs_review").slice(0, 2).map((item) => ({ type: "field" as const, id: item.id, label: item.invoiceNumber })),
    };
  }

  const lower = prompt.toLowerCase();
  const mismatch = invoice.validation.findings.find((finding) => finding.status === "fail");
  const review = invoice.validation.findings.find((finding) => finding.status === "review");
  if (lower.includes("line") || lower.includes("math") || lower.includes("total")) {
    if (invoice.status === "processing") {
      return {
        text: "This document is still moving through ingestion and extraction. Amounts remain blank until the mock extraction finishes; there is no result to reconcile yet.",
        citations: [{ type: "field", id: "total", label: "Total · awaiting extraction" }],
      };
    }
    return {
      text: mismatch
        ? `${mismatch.message} The extracted subtotal is ${formatMoney(invoice.subtotal, invoice.currency)} and the extracted total is ${formatMoney(invoice.total, invoice.currency)}. The source evidence should be checked before you save an edit.`
        : `The extracted subtotal, tax, and total reconcile within the ${invoice.validation.tolerance.toFixed(2)} ${invoice.currency} tolerance. I found ${invoice.lineItems.length} line item${invoice.lineItems.length === 1 ? "" : "s"}; quantities and unit prices are available in the extracted data tab.`,
      citations: mismatch ? [{ type: "finding", id: mismatch.id, label: mismatch.ruleId }, ...invoice.lineItems.slice(0, 1).map((item) => ({ type: "line_item" as const, id: item.id, label: item.sku }))] : invoice.lineItems.slice(0, 2).map((item) => ({ type: "line_item" as const, id: item.id, label: item.sku })),
    };
  }
  return {
    text: review
      ? `${invoice.invoiceNumber} is marked for review because ${review.message.toLowerCase()} The extraction confidence is ${(invoice.confidence * 100).toFixed(1)}%. Compare the cited source text with the extracted fields; keep any unsupported value blank.`
      : `${invoice.vendor} invoice ${invoice.invoiceNumber} is ${invoice.status.replace("_", " ")}. The total is ${formatMoney(invoice.total, invoice.currency)} with ${(invoice.confidence * 100).toFixed(1)}% extraction confidence.`,
    citations: review ? [{ type: "finding", id: review.id, label: review.ruleId }] : [{ type: "field", id: "total", label: "Invoice total" }],
  };
}
