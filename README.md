# DocuFlow AI

DocuFlow AI is a Python project for processing invoice and purchase order PDFs. It includes PDF validation and text extraction, OCR for scanned documents, document and invoice models, and early workflow and evaluation components.

## What it does

The document ingestion code can:

1. Check that a file is a non-empty PDF within the 20 MB default size limit.
2. Extract embedded text and metadata from readable PDFs.
3. Flag scanned PDFs that need OCR and run OCR with PaddleOCR.

Invoice extraction, purchase order matching, and the LLM workflow are still under development.

## Requirements

- Python 3.12 or 3.13
- [uv](https://docs.astral.sh/uv/) for dependency management

OCR uses PaddleOCR and PaddlePaddle, which are installed with the project dependencies. OCR may download model files the first time it runs.

## Install

```bash
git clone https://github.com/KanekiEzz/docuflow-ai.git
cd docuflow-ai
uv sync --all-groups
```

The `uv sync` command creates the virtual environment and installs the application and development dependencies from `pyproject.toml` and `uv.lock`.

## Try PDF ingestion

After installation, run this from the repository root to validate and extract text from a sample invoice:

```bash
uv run python - <<'PY'
from pathlib import Path

from docuflow.ingestion.file_validator import create_document
from docuflow.ingestion.pdf_parser import parse_pdf

pdf_path = Path("data/invoices/invoice_51109301.pdf")
document, validation = create_document(pdf_path)

if document is None:
    raise SystemExit(f"PDF validation failed: {validation.error_message}")

result = parse_pdf(document.file_path)
if not result.is_success:
    raise SystemExit(f"PDF parsing failed: {result.error_message}")

print(f"File: {document.filename}")
print(f"Pages: {result.page_count}")
print(f"Needs OCR: {result.needs_ocr}")
print(result.text[:1000] or "No embedded text found.")
PY
```

For a scanned PDF where `needs_ocr` is `True`, call `perform_ocr(pdf_path)` from `docuflow.ingestion.ocr` to extract text with PaddleOCR.

## Configuration

The settings module reads `MODEL_NAME` and `MODEL_BASE_URL` from `.env`. Copy `.env.example` and edit the values if you are working on the Ollama integration:

```bash
cp .env.example .env
```

The LLM client and end-to-end workflow are not yet ready to run as an application. PDF validation and parsing do not require Ollama.

## Development commands

```bash
make test       # Run the test suite
make lint       # Check Python style with Ruff
make format     # Format Python files with Ruff
make check      # Run lint and tests
```

You can also run the tests directly with `uv run pytest -v`.

## Current run status

There is no working HTTP server or command-line application entry point yet. `make run` is present in the Makefile, but `src/docuflow/main.py` currently refers to a FastAPI app that has not been defined. Use the PDF ingestion example above to run the implemented functionality.

## Project layout

```text
src/docuflow/
├── agents/       # Extraction, retrieval, and decision agents
├── config/       # Application settings and prompts
├── evaluation/   # Dataset and evaluation utilities
├── graph/        # Workflow state and routing
├── ingestion/    # PDF validation, parsing, and OCR
├── models/       # Document, invoice, and purchase order models
├── nodes/        # Workflow processing steps
└── tools/        # Model and document search clients

data/             # Sample invoice PDFs and batch CSV
tests/            # Unit and workflow tests
notebooks/        # Experiments
```


### Architecture
```text

PDF
 ↓
Loader / OCR
 ↓
Document Text
 ↓
LLM Extraction
 ↓
Extracted Data
 ↓
Semantic Normalization
 ↓
Invoice Model
 ↓
Python Calculations
 ↓
Invoice Validation
```
