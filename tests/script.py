
from docuflow.agents.extraction_agent import extract_invoice_with_context
from docuflow.ingestion.loader import load_document
from docuflow.validation.invoice_validator import validate_invoice

doc = load_document("data/invoices/invoice_51109302.pdf")
assert doc.is_success, doc.error_message

extraction = extract_invoice_with_context(doc.text)

invoice = extraction.invoice

result = validate_invoice(
    invoice,
    has_explicit_net_column=extraction.has_explicit_net_column,
    has_explicit_gross_column=extraction.has_explicit_gross_column,
)

print(invoice.invoice_number, len(invoice.line_items))
print(result.status, result.findings)
