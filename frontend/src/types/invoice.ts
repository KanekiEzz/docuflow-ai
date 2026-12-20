export type InvoiceStatus =
  | "approved"
  | "needs_review"
  | "discrepancy"
  | "processing"
  | "failed";

export type PipelineStepStatus = "complete" | "active" | "waiting" | "failed";

export interface InvoiceLineItem {
  id: string;
  description: string;
  sku: string;
  quantity: number | null;
  unitPrice: number | null;
  taxRate: number | null;
  netAmount: number | null;
  grossAmount: number | null;
}

export interface ValidationEvidence {
  page: number;
  field: string;
  snippet: string;
  value?: string;
}

export interface ValidationFinding {
  id: string;
  ruleId: string;
  title: string;
  message: string;
  severity: "info" | "warning" | "error";
  status: "pass" | "fail" | "review";
  field?: string;
  lineItemId?: string;
  expected?: number;
  actual?: number;
  evidence: ValidationEvidence[];
}

export interface ValidationRun {
  id: string;
  status: "valid" | "invalid" | "needs_review";
  tolerance: number;
  completedAt: string;
  findings: ValidationFinding[];
}

export interface PipelineStep {
  id: "ingestion" | "extraction" | "validation" | "human_review";
  label: string;
  status: PipelineStepStatus;
  durationMs?: number;
  detail: string;
  confidence?: number;
}

export interface ExecutionEvent {
  timestamp: string;
  level: "info" | "success" | "warning" | "error";
  message: string;
  node?: string;
}

export interface InvoiceRecord {
  id: string;
  invoiceNumber: string;
  vendor: string;
  vendorTaxId: string;
  vendorAddress: string;
  customer: string;
  issueDate: string;
  dueDate: string;
  currency: string;
  subtotal: number | null;
  tax: number | null;
  total: number | null;
  confidence: number;
  status: InvoiceStatus;
  filename: string;
  pageCount: number;
  receivedAt: string;
  lineItems: InvoiceLineItem[];
  validation: ValidationRun;
  pipeline: PipelineStep[];
  trace: ExecutionEvent[];
}

export type Citation =
  | { type: "finding"; id: string; label: string }
  | { type: "line_item"; id: string; label: string }
  | { type: "field"; id: string; label: string };

export interface CopilotReply {
  text: string;
  citations: Citation[];
}

export interface DashboardStats {
  totalProcessed: number;
  autoApprovedRate: number;
  pendingReview: number;
  flaggedDiscrepancies: number;
}
