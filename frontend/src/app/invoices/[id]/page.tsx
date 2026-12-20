import { InvoiceWorkspace } from "@/components/workspace/InvoiceWorkspace";

export default async function InvoiceDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <InvoiceWorkspace invoiceId={id} />;
}
