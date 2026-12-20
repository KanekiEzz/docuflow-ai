import { Check, CircleAlert, Clock3, LoaderCircle, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { InvoiceStatus } from "@/types/invoice";

const statusMeta: Record<InvoiceStatus, { label: string; variant: "success" | "warning" | "danger" | "info"; icon: typeof Check }> = {
  approved: { label: "Approved", variant: "success", icon: Check },
  needs_review: { label: "Needs review", variant: "warning", icon: Clock3 },
  discrepancy: { label: "Discrepancy", variant: "danger", icon: CircleAlert },
  processing: { label: "Processing", variant: "info", icon: LoaderCircle },
  failed: { label: "Failed", variant: "danger", icon: X },
};

export function StatusBadge({ status, compact = false }: { status: InvoiceStatus; compact?: boolean }) {
  const meta = statusMeta[status];
  const Icon = meta.icon;
  return <Badge variant={meta.variant} className={compact ? "px-1.5" : undefined}><Icon className={`size-3 ${status === "processing" ? "animate-spin" : ""}`} />{!compact && meta.label}</Badge>;
}
