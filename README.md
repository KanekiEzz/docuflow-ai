Proposed document pipeline
1. File validation
   
   Check extension, file size, MIME type, upload integrity.
2. PDF parsing
   
   Check whether PDF opens, pages exist, and content is readable.
3. Text extraction / OCR
   
   Text-based PDF → PyMuPDF or pypdf.
   
   Scanned PDF → OCR fallback.
4. Content quality checks
   
   Empty text, missing pages, unreadable content, incomplete documents.
5. LLM extraction
   
   Extract invoice number, supplier, dates, amounts, line items...
6. Business validation
   
   Validate totals, required fields, PO matching and discrepancies.



   docuflow-ai/
│
├── data/
│   └── invoices/
│   └── batch_1.csv
│
│
│
├── src/
│   └── docuflow/
│       │
│       ├── main.py
│       │
│       ├── config/
│       │   ├── settings.py
│       │   └── prompts.py
│       │
│       ├── ingestion/
│       │   ├── loader.py
│       │   ├── file_validator.py
│       │   ├── pdf_parser.py
│       │   ├── ocr.py
│       │   ├── normalizer.py
│       │   └── errors.py
│       │
│       ├── models/
│       │   ├── invoice.py
│       │   ├── purchase_order.py
│       │   ├── document.py
│       │   └── workflow_state.py
│       │
│       ├── agents/
│       │   ├── extraction_agent.py
│       │   ├── retrieval_agent.py
│       │   └── decision_agent.py
│       │
│       ├── nodes/
│       │   ├── validate_document.py
│       │   ├── extract_invoice.py
│       │   ├── validate_invoice.py
│       │   ├── match_purchase_order.py
│       │   └── human_review.py
│       │
│       ├── tools/
│       │   ├── ollama_client.py
│       │   └── document_search.py
│       │
│       ├── graph/
│       │   ├── state.py
│       │   ├── routing.py
│       │   └── workflow.py
│       │
│       └── evaluation/
│           ├── dataset.py
│           ├── metrics.py
│           └── evaluate.py
│
├── tests/
│   ├── ingestion/
│   │   ├── test_file_validator.py
│   │   ├── test_pdf_parser.py
│   │   └── test_ocr.py
│   │
│   ├── test_extraction.py
│   ├── test_validation.py
│   ├── test_matching.py
│   └── test_workflow.py
│
├── notebooks/
├── pyproject.toml
├── Makefile
└── README.md