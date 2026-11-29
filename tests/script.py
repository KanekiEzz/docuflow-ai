from docuflow.agents.extraction_agent import extract_invoice
from docuflow.ingestion.loader import load_document
from docuflow.validation.invoice_validator import validate_invoice

doc = load_document("data/invoices/invoice_51109302.pdf")
assert doc.is_success, doc.error_message

invoice = extract_invoice(doc.text)   # Ollama
result = validate_invoice(invoice)    # pure Python

print(invoice.invoice_number, len(invoice.line_items))  # 51109302 6
print(result.status, result.findings)                    # valid []